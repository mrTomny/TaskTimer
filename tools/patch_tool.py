"""TOMNY LABS verified source patch engine (stdlib only, Python 3.12+).

PowerShell entry points use this engine; it never imports the application.
Restore data lives in Root/.patch-backups, independently of the ZIP directory.
"""
from __future__ import annotations
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tempfile
import uuid


class PatchError(RuntimeError):pass


def sha(path):
    digest=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):digest.update(block)
    return digest.hexdigest()


def json_write(path,value):
    path=Path(path)
    fd,tmp=tempfile.mkstemp(prefix='.journal-',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as stream:
            json.dump(value,stream,ensure_ascii=False,indent=2);stream.flush();os.fsync(stream.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)


def linked(path):
    return path.is_symlink() or (hasattr(path,'is_junction') and path.is_junction())


def safe_path(root,relative):
    if not isinstance(relative,str) or not relative or '\\' in relative or ':' in relative:
        raise PatchError('Unsafe manifest path')
    parts=PurePosixPath(relative)
    if parts.is_absolute() or '..' in parts.parts or '.' in parts.parts:
        raise PatchError('Unsafe manifest path')
    path=root.joinpath(*parts.parts)
    for node in [path,*path.parents]:
        if node==root.parent:break
        if linked(node):raise PatchError('Linked/reparse target refused: '+relative)
    if path.resolve()!=root.resolve().joinpath(*parts.parts):
        raise PatchError('Target escaped Root')
    return path


@contextmanager
def locked_existing(path, *, create=False):
    if not path.exists() and not create:
        yield;return
    if linked(path):raise PatchError('Linked lock file refused')
    stream=path.open('a+b' if create else 'r+b');acquired=False
    try:
        if os.name=='nt':
            import msvcrt
            stream.seek(0,2)
            if stream.tell()==0:
                if not create:raise PatchError('Invalid existing lock file')
                stream.write(b'\0');stream.flush()
            stream.seek(0)
            try:msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
            except OSError as exc:raise PatchError('Project/application is busy') from exc
        else:
            import fcntl
            try:fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except OSError as exc:raise PatchError('Project/application is busy') from exc
        acquired=True;yield
    finally:
        if acquired:
            if os.name=='nt':stream.seek(0);msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)
            else:fcntl.flock(stream,fcntl.LOCK_UN)
        stream.close()


class Patch:
    def __init__(self,package,root):
        self.package=Path(package).absolute()
        self.root=Path(root).absolute()
        if self.root.name!='TaskTimer-4-DEV' or linked(self.root):
            raise PatchError('Only a real TaskTimer-4-DEV directory is allowed; production is forbidden')
        if self.root.exists() and not self.root.is_dir():raise PatchError('Root is not a directory')
        if not self.root.parent.is_dir():raise PatchError('Root parent does not exist')
        if self.root.exists() and self.root.resolve()!=self.root.parent.resolve()/self.root.name:
            raise PatchError('Redirected Root refused')
        self.manifest=json.loads((self.package/'manifest.json').read_text('utf-8'))
        self.name=self.manifest.get('package','')
        if not re.fullmatch(r'TaskTimer 4\.0 - [A-Za-z0-9 _-]+',self.name):raise PatchError('Invalid package identity')
        self.files=self.manifest.get('files',[])
        if not isinstance(self.files,list) or not self.files:raise PatchError('Empty patch manifest')
        names=set()
        for entry in self.files:
            rel=entry.get('path','');safe_path(self.root,rel)
            if rel.casefold() in names:raise PatchError('Duplicate manifest path')
            names.add(rel.casefold())
            if (any(p.startswith('.') or p.lower() in ('updates','backups','profiles','runtime-data') for p in PurePosixPath(rel).parts)
                or Path(rel).suffix.lower() in ('.db','.sqlite','.exe','.env')
                or Path(rel).name.lower() in ('settings.json','settings_test.json','tasks.json','tasks_test.json','chat_history.json')):
                raise PatchError('User data/runtime path forbidden: '+rel)
            if not re.fullmatch(r'[0-9a-f]{64}',entry.get('sha256','')):raise PatchError('Invalid payload SHA-256')
            before=entry.get('before_sha256')
            if before is not None and not re.fullmatch(r'[0-9a-f]{64}',before):raise PatchError('Invalid preimage SHA-256')
        self.store=safe_path(self.root,'.patch-backups/'+self.name)
        self.fresh=self.manifest.get('full_snapshot',False) and (not self.root.exists() or not any((self.root/e['path']).exists() for e in self.files))

    @contextmanager
    def idle(self):
        appdata=os.environ.get('APPDATA')
        path=Path(appdata)/'.tasktimer-v4-test.lock' if appdata else None
        if path is not None:
            with locked_existing(path):
                with locked_existing(Path(appdata)/'.tasktimer-v4-work.lock'):yield
        else:yield

    def verify(self, *, installed=False, payload=True, check_idle=True):
        for module in self.manifest.get('required_modules',[]):
            if importlib.util.find_spec(module) is None:
                raise PatchError('Required dependency missing: '+module+'; prepare the environment before verify')
        if payload:
            for entry in self.files:
                p=safe_path(self.package/'files',entry['path'])
                if not p.is_file() or sha(p)!=entry['sha256']:raise PatchError('Payload SHA-256 mismatch: '+entry['path'])
            for rel,digest in self.manifest.get('control_files',{}).items():
                p=safe_path(self.package,rel)
                if not p.is_file() or sha(p)!=digest:raise PatchError('Control file SHA-256 mismatch: '+rel)
        for entry in self.files:
            target=safe_path(self.root,entry['path'])
            actual=sha(target) if target.is_file() else None
            allowed={entry['sha256']} if installed else {entry['before_sha256'],entry['sha256']}
            if self.fresh and not installed:allowed.add(None)
            if actual not in allowed:raise PatchError('Source version/hash differs: '+entry['path'])
            if target.exists() and not target.is_file():raise PatchError('Target is not a file: '+entry['path'])
        for rel,digest in self.manifest.get('guard_files',{}).items():
            target=safe_path(self.root,rel)
            if self.fresh and not installed and not target.exists():continue
            if not target.is_file() or sha(target)!=digest:raise PatchError('Approved asset changed: '+rel)
        if check_idle:
            with self.idle():pass
        return True

    def _journal(self,installation_id=None):
        if not self.store.is_dir() or linked(self.store):raise PatchError('Installation journal not found')
        if installation_id and not re.fullmatch(r'\d{8}T\d{12}-[0-9a-f]{8}',installation_id):
            raise PatchError('Invalid installation id')
        choices=[self.store/installation_id] if installation_id else sorted(self.store.iterdir(),reverse=True)
        for folder in choices:
            if not re.fullmatch(r'\d{8}T\d{12}-[0-9a-f]{8}',folder.name):continue
            if linked(folder):raise PatchError('Linked journal refused')
            path=folder/'installation.json'
            if path.is_file() and not linked(path):
                value=json.loads(path.read_text('utf-8'))
                if value.get('package')==self.name and value.get('root')==str(self.root) and value.get('state') in ('installed','installing','failed','rolling_back'):
                    return folder,value
        raise PatchError('Matching active installation journal not found')

    def install(self):
        self.verify()
        with self.idle():
            self.root.mkdir(exist_ok=True)
            store=safe_path(self.root,'.patch-backups')
            store.mkdir(exist_ok=True)
            self.store=store/self.name;self.store.mkdir(exist_ok=True)
            with locked_existing(store/'.install.lock',create=True):
                # Recheck after acquiring the mutation lock.
                self.verify(check_idle=False)
                key=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')+'-'+uuid.uuid4().hex[:8]
                folder=self.store/key;folder.mkdir()
                journal={'package':self.name,'root':str(self.root),'state':'installing','changes':[],
                         'applied':[],'tests_passed':False,'manifest_sha256':sha(self.package/'manifest.json')}
                for entry in self.files:
                    target=safe_path(self.root,entry['path'])
                    if target.is_file() and sha(target)==entry['sha256']:continue
                    before=sha(target) if target.is_file() else None
                    if before is not None:
                        original=safe_path(folder/'originals',entry['path'])
                        original.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(target,original)
                        if sha(original)!=before:raise PatchError('Backup SHA-256 mismatch')
                    journal['changes'].append({**entry,'actual_before':before})
                # Keep rollback engine/scripts with the originals, independent of ZIP.
                for name in ('patch_tool.py','manifest.json','rollback.ps1','common.ps1'):
                    source=self.package/name
                    if source.is_file():shutil.copy2(source,folder/name)
                json_write(folder/'installation.json',journal)
                try:
                    for entry in journal['changes']:
                        target=safe_path(self.root,entry['path']);target.parent.mkdir(parents=True,exist_ok=True)
                        fd,tmp=tempfile.mkstemp(prefix='.tt4-install-',dir=target.parent);os.close(fd)
                        try:
                            shutil.copy2(self.package/'files'/entry['path'],tmp)
                            if sha(tmp)!=entry['sha256']:raise PatchError('Staged payload changed')
                            # Persist intent before replacement for crash recovery.
                            journal['applied'].append(entry['path']);json_write(folder/'installation.json',journal)
                            os.replace(tmp,target)
                        finally:
                            if os.path.exists(tmp):os.unlink(tmp)
                    self.verify(installed=True,check_idle=False)
                    journal['state']='installed';json_write(folder/'installation.json',journal)
                except BaseException:
                    journal['state']='failed';json_write(folder/'installation.json',journal)
                    self._restore(folder,journal,partial=True)
                    raise
                return folder

    def _restore(self,folder,journal,*,partial=False):
        entries=[x for x in journal['changes'] if x['path'] in journal['applied']]
        allowed_entries={e['path']:e for e in self.files}
        for entry in entries:
            approved=allowed_entries.get(entry.get('path'))
            if approved is None or approved['sha256']!=entry.get('sha256'):
                raise PatchError('Journal contains a foreign file')
        # Preflight ALL targets and originals before restoring any target.
        for entry in entries:
            target=safe_path(self.root,entry['path'])
            actual=sha(target) if target.is_file() else None
            allowed={entry['sha256']}
            if partial:allowed.add(entry['actual_before'])
            if actual not in allowed:raise PatchError('Rollback blocked: post-install edits in '+entry['path'])
            if entry['actual_before'] is not None:
                original=safe_path(folder/'originals',entry['path'])
                if not original.is_file() or sha(original)!=entry['actual_before']:raise PatchError('Rollback original missing/corrupt')
        journal['state']='rolling_back';journal['tests_passed']=False
        json_write(folder/'installation.json',journal)
        for entry in reversed(entries):
            target=safe_path(self.root,entry['path'])
            if entry['actual_before'] is None:
                if target.exists():target.unlink()
            else:
                fd,tmp=tempfile.mkstemp(prefix='.tt4-rollback-',dir=target.parent);os.close(fd)
                try:
                    shutil.copy2(folder/'originals'/entry['path'],tmp)
                    os.replace(tmp,target)
                finally:
                    if os.path.exists(tmp):os.unlink(tmp)
                if sha(target)!=entry['actual_before']:raise PatchError('Restored original SHA-256 mismatch')
        journal['state']='rolled_back';journal['tests_passed']=False
        json_write(folder/'installation.json',journal)

    def rollback(self,installation_id=None):
        with self.idle():
            with locked_existing(self.root/'.patch-backups'/'.install.lock',create=True):
                folder,journal=self._journal(installation_id)
                self._restore(folder,journal,partial=journal['state']!='installed')
                return folder

    def test(self,installation_id=None):
        self.verify(installed=True)
        folder,journal=self._journal(installation_id)
        if journal['state']!='installed':raise PatchError('Installation is incomplete')
        journal['tests_passed']=False;json_write(folder/'installation.json',journal)
        command=[sys.executable,'-B',str(self.root/'tools/run_checks.py'),'--report',str(folder/'test-results.json')]
        subprocess.run(command,cwd=self.root,check=True)
        subprocess.run([sys.executable,'-B',str(self.root/'tools/gui_smoke.py'),'--quick'],cwd=self.root,check=True,timeout=90)
        subprocess.run([sys.executable,'-B',str(self.root/'tools/gui_smoke.py'),'--work-profile','--quick'],cwd=self.root,check=True,timeout=90)
        self.verify(installed=True)
        journal['tests_passed']=True;journal['tested_python']=sys.version
        json_write(folder/'installation.json',journal)
        return folder

    def launch(self,installation_id=None,*,smoke=False):
        self.verify(installed=True)
        _,journal=self._journal(installation_id)
        if not journal.get('tests_passed') or journal.get('state')!='installed':
            raise PatchError('Run test.ps1 successfully after installation before launch')
        if journal.get('tested_python')!=sys.version:raise PatchError('Python differs from tested runtime')
        executable=Path(sys.executable)
        if os.name=='nt' and executable.with_name('pythonw.exe').is_file():executable=executable.with_name('pythonw.exe')
        command=[str(executable),'-B',str(self.root/'run_tasktimer_v4.py')]
        if smoke:command.extend(['--test','--smoke-test'])
        process=subprocess.Popen(command,cwd=self.root)
        if smoke:
            try:code=process.wait(timeout=45)
            except subprocess.TimeoutExpired:
                process.terminate();process.wait(timeout=10)
                raise PatchError('Smoke launch timed out')
            if code:raise PatchError('Smoke launch failed: '+str(code))
        return process.pid


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',required=True,type=Path)
    parser.add_argument('--package',type=Path,default=Path(__file__).resolve().parent)
    parser.add_argument('--action',choices=('verify','install','test','launch','rollback'),required=True)
    parser.add_argument('--installation-id')
    parser.add_argument('--smoke-launch',action='store_true',help='QA only: wait for the isolated launch/exit smoke')
    args=parser.parse_args()
    try:
        if sys.version_info<(3,12):raise PatchError('Python 3.12+ is required for this source patch')
        patch=Patch(args.package,args.root)
        if args.action=='verify':
            patch.verify();value='payload, preimage/installed hashes, asset guards, TEST isolation'
            print('PASS payload/control SHA-256 and expected source hashes')
            print('PASS approved asset guards, DEV root, TEST-profile idle check')
            print('PASS required Python modules present')
            print('NOT TESTED clean Windows EXE/native acceptance by source verify')
        elif args.action=='install':value=patch.install()
        elif args.action=='test':value=patch.test(args.installation_id)
        elif args.action=='launch':value='PID '+str(patch.launch(args.installation_id,smoke=args.smoke_launch))
        else:value=patch.rollback(args.installation_id)
        print('PASS '+args.action+' · '+str(value));return 0
    except (PatchError,OSError,ValueError,subprocess.SubprocessError) as exc:
        print('FAIL '+str(exc),file=sys.stderr);return 1


if __name__=='__main__':raise SystemExit(main())
