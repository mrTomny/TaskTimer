"""Full TEST data snapshots, verified staged restore and crash rollback.

Only whitelisted data files enter a snapshot. Models, binaries, logs and
device credentials are deliberately excluded. All restore writes stay in TEST.
"""
from contextlib import closing
from pathlib import Path,PurePosixPath
from datetime import datetime,timezone
import hashlib,json,os,re,shutil,sqlite3,tempfile,uuid
from . import backup_live_access as base

FULL_RE=re.compile(r'^FULL-(TEST|WORK|SAFETY)-\d{8}T\d{6}-[0-9a-f]{8}$')
PENDING='.v4-full-restore-pending'
CORE={'tasks_test.db','settings_test.json'}
OPTIONAL={'AthenaMiniV4/chat_history.json','mini_players_v4/crystal_window.json'}
IMAGES={'.png','.jpg','.jpeg','.webp','.bmp'}


def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        while block:=f.read(1024*1024):h.update(block)
    return h.hexdigest()


def safe(root,name):
    if not isinstance(name,str) or '\\' in name or ':' in name:raise ValueError('Unsafe snapshot name')
    rel=PurePosixPath(name)
    if rel.is_absolute() or '..' in rel.parts or not rel.parts:raise ValueError('Unsafe snapshot name')
    if name not in CORE|OPTIONAL and not (rel.parts[0]=='screenshots' and len(rel.parts)>1 and rel.suffix.lower() in IMAGES):raise ValueError('Unexpected data file')
    target=root.joinpath(*rel.parts)
    for node in (target,*target.parents):
        if node==root.parent:break
        if node.is_symlink() or (hasattr(node,'is_junction') and node.is_junction()):raise OSError('Redirected snapshot path')
    if target.resolve()!=root.resolve().joinpath(*rel.parts):raise OSError('Escaped snapshot root')
    return target


def folder(profile):
    target=profile/'FullBackups';base._guard_folder(target,profile);target.mkdir(exist_ok=True);return target


def manifest(root,files,kind=None,path_map=None):
    kind=kind or base.profile_kind()
    return {'format':'tasktimer-v4-full-1','kind':kind,'created_utc':datetime.now(timezone.utc).isoformat(),
            'files':{name:{'size':safe(root,name).stat().st_size,'sha256':sha(safe(root,name))} for name in files},
            'path_map':path_map or {}}


def validate(root,kind=None):
    kind=kind or base.profile_kind()
    if root.is_symlink() or (hasattr(root,'is_junction') and root.is_junction()):raise OSError('Linked full snapshot')
    meta=root/'manifest.json'
    if meta.is_symlink() or meta.stat().st_size>4*1024*1024:raise ValueError('Invalid full manifest')
    value=json.loads(meta.read_text('utf-8'))
    if not isinstance(value,dict):raise ValueError('Invalid full manifest')
    files=value.get('files')
    if value.get('format')!='tasktimer-v4-full-1' or value.get('kind')!=kind or not isinstance(files,dict) or not CORE<=files.keys() or len(files)>10000:raise ValueError('Invalid full snapshot')
    total=0
    for name,entry in files.items():
        path=safe(root,name)
        if not isinstance(entry,dict) or not path.is_file() or path.stat().st_size!=entry.get('size') or sha(path)!=entry.get('sha256'):raise ValueError('Full snapshot checksum mismatch')
        total+=path.stat().st_size
    if total>4*1024**3:raise ValueError('Snapshot too large')
    mapping=value.get('path_map',{})
    if not isinstance(mapping,dict) or any(not isinstance(k,str) or not k or len(k)>4096 or not isinstance(v,str) or v not in files or not v.startswith('screenshots/') for k,v in mapping.items()):raise ValueError('Invalid attachment map')
    base._validate_pair(root)
    if 'AthenaMiniV4/chat_history.json' in files:
        path=safe(root,'AthenaMiniV4/chat_history.json')
        if path.stat().st_size>1024*1024:raise ValueError('History too large')
        history=json.loads(path.read_text('utf-8'))
        if not isinstance(history,list) or any(not isinstance(x,dict) or x.get('role') not in ('user','athena') or not isinstance(x.get('text'),str) or len(x['text'])>3500 for x in history):raise ValueError('Invalid conversation history')
    return value


def create(host,kind=None):
    kind=kind or base.profile_kind()
    if kind!=base.profile_kind():raise ValueError('Only TEST snapshots may be created manually')
    profile=base._profile_for_host(host);parent=folder(profile)
    name='FULL-'+kind+'-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')+'-'+uuid.uuid4().hex[:8]
    with tempfile.TemporaryDirectory(prefix='.full-building-',dir=parent) as tmp:
        dest=Path(tmp);files=set(CORE);mapping={}
        with closing(base._db_connection_readonly(base.live_path(profile,'tasks_test.db'))) as source,closing(sqlite3.connect(dest/'tasks_test.db')) as target:source.backup(target)
        shutil.copy2(base.live_path(profile,'settings_test.json'),dest/'settings_test.json')
        for rel in OPTIONAL:
            path=safe(profile,rel);out=safe(dest,rel);out.parent.mkdir(parents=True,exist_ok=True)
            if path.exists():shutil.copy2(path,out);files.add(rel)
        # An absent history is still a meaningful empty conversation snapshot.
        history='AthenaMiniV4/chat_history.json'
        if history not in files:safe(dest,history).write_text('[]',encoding='utf-8');files.add(history)
        settings=json.loads((dest/'settings_test.json').read_text('utf-8'))
        screenshot_root=Path(settings.get('screenshots_dir') or profile/'screenshots')
        from tabs.screenshot_paths import validate_screenshot_folder
        if screenshot_root.exists():
            screenshot_root=Path(validate_screenshot_folder(str(screenshot_root),profile))
            for path in screenshot_root.rglob('*'):
                if path.is_symlink() or (hasattr(path,'is_junction') and path.is_junction()):raise OSError('Linked screenshot refused')
                if path.is_file() and path.suffix.lower() in IMAGES:
                    rel='screenshots/'+path.relative_to(screenshot_root).as_posix();out=safe(dest,rel);out.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,out);files.add(rel);mapping[str(path)]=rel
                    if len(files)>10000:raise ValueError('Too many screenshot files')
        # Include screenshots still referenced after the selected folder changed.
        from visual_prototype_v4.live_adapter import SCREENSHOT_RE
        from html import unescape
        def text_values(value,depth=0):
            if depth>6:return
            if isinstance(value,str):
                try:decoded=json.loads(value)
                except (ValueError,TypeError):yield value;return
                if decoded!=value:yield from text_values(decoded,depth+1)
                else:yield value
            elif isinstance(value,dict):
                for child in value.values():yield from text_values(child,depth+1)
            elif isinstance(value,list):
                for child in value:yield from text_values(child,depth+1)
        with closing(sqlite3.connect(dest/'tasks_test.db')) as db:
            referenced=set()
            for table,column in (('tasks','notes'),('tasks','history'),('notes','content'),('v4_change_journal','changes'),('v4_journal_heads','image')):
                if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone():continue
                for (value,) in db.execute('SELECT '+column+' FROM '+table):
                    for text in text_values(value):referenced.update(SCREENSHOT_RE.findall(unescape(text)))
            for name_in_note in referenced:
                path=Path(name_in_note.strip().strip('"'))
                if path.is_symlink() or (hasattr(path,'is_junction') and path.is_junction()):raise OSError('Linked referenced screenshot')
                if not path.is_file() or path.suffix.lower() not in IMAGES or str(path) in mapping:continue
                validate_screenshot_folder(str(path.parent),profile)
                rel='screenshots/imported/'+hashlib.sha256(str(path).encode()).hexdigest()[:16]+path.suffix.lower()
                out=safe(dest,rel);out.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,out);files.add(rel);mapping[str(path)]=rel
                if len(files)>10000:raise ValueError('Too many screenshot files')
        base._write_json(dest/'manifest.json',manifest(dest,files,kind,mapping));validate(dest,kind)
        final=parent/name;dest.rename(final)
        try:validate(final,kind)
        except Exception:shutil.rmtree(final);raise
    return name


def list_backups(host):
    profile=base._profile_for_host(host)
    return sorted((p.name for p in folder(profile).iterdir() if p.is_dir() and FULL_RE.fullmatch(p.name) and p.name.startswith('FULL-'+base.profile_kind()+'-')),reverse=True)


def rewrite_paths(db_file,mapping):
    from html import escape
    replacements=[]
    for old,new in mapping.items():
        for a,b in ((old,new),(escape(old),escape(new))):
            replacements.append((a,b))
            for ascii_mode in (False,True):
                x,y=a,b
                for _ in range(4):
                    x=json.dumps(x,ensure_ascii=ascii_mode)[1:-1];y=json.dumps(y,ensure_ascii=ascii_mode)[1:-1]
                    replacements.append((x,y))
    replacements=sorted(set(replacements),key=lambda pair:len(pair[0]),reverse=True)
    quote=lambda text:'"'+text.replace('"','""')+'"'
    with closing(sqlite3.connect(db_file)) as db,db:
        tables=[r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        for table in tables:
            columns=[r[1] for r in db.execute('PRAGMA table_info('+quote(table)+')') if 'TEXT' in r[2].upper()]
            for column in columns:
                for rowid,value in db.execute('SELECT rowid,'+quote(column)+' FROM '+quote(table)).fetchall():
                    if not isinstance(value,str):continue
                    new=value
                    for old,target in replacements:new=new.replace(old,target)
                    if new!=value:db.execute('UPDATE '+quote(table)+' SET '+quote(column)+'=? WHERE rowid=?',(new,rowid))



def stage(host,name):
    profile=base._profile_for_host(host)
    if not isinstance(name,str) or not FULL_RE.fullmatch(name) or not name.startswith('FULL-'+base.profile_kind()+'-'):raise ValueError('Invalid full backup name')
    source=folder(profile)/name;meta=validate(source)
    pending=profile/PENDING
    if pending.exists() or (profile/base.PENDING).exists():raise ValueError('Restore already pending')
    with tempfile.TemporaryDirectory(prefix='.full-stage-',dir=profile) as tmp:
        dest=Path(tmp)
        for rel in meta['files']:
            out=safe(dest,rel);out.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(safe(source,rel),out)
        mapping={old:str(safe(profile,rel)) for old,rel in meta.get('path_map',{}).items()}
        rewrite_paths(dest/'tasks_test.db',mapping)
        settings=json.loads((dest/'settings_test.json').read_text('utf-8'));settings['screenshots_dir']=str(profile/'screenshots')
        (dest/'settings_test.json').write_text(json.dumps(settings,ensure_ascii=False),encoding='utf-8')
        base._write_json(dest/'manifest.json',manifest(dest,meta['files']))
        validate(dest);dest.rename(pending)
    return name


def replace_file(source,target):
    target.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.full-restore-',dir=target.parent);os.close(fd)
    try:shutil.copy2(source,tmp);os.replace(tmp,target)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)


def live_target(profile,rel):
    return base.live_path(profile,rel) if rel in CORE else safe(profile,rel)


def rollback(profile,pending,marker,incoming):
    name=marker.get('safety','')
    if not FULL_RE.fullmatch(name) or not name.startswith('FULL-SAFETY-'):raise ValueError('Invalid full safety name')
    safety=folder(profile)/name;meta=validate(safety,'SAFETY');targets=marker.get('targets')
    if not isinstance(targets,dict) or set(targets)!=set(incoming['files']):raise ValueError('Invalid restore journal')
    for rel,digest in targets.items():
        target=live_target(profile,rel)
        if digest is None:
            if target.exists():
                if sha(target)!=incoming['files'][rel]['sha256']:raise OSError('Unrecognized file changed during recovery')
                target.unlink()
        else:
            if rel not in meta['files'] or meta['files'][rel]['sha256']!=digest:raise ValueError('Safety image mismatch')
            replace_file(safe(safety,rel),target)
    base._validate_pair(profile)


def apply_pending():
    profile=base.verify_test_launch_context();pending=profile/PENDING
    if not pending.exists():return False
    base._guard_folder(pending,profile);incoming=validate(pending);marker_path=pending/'applying.json'
    if marker_path.exists():
        if marker_path.is_symlink():raise OSError('Linked recovery journal')
        rollback(profile,pending,json.loads(marker_path.read_text('utf-8')),incoming);shutil.rmtree(pending);return False
    if (profile/base.PENDING).exists():raise ValueError('Two restores are pending')
    base._checkpoint_existing_db(base.live_path(profile,'tasks_test.db'))
    safety_name='FULL-SAFETY-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')+'-'+uuid.uuid4().hex[:8]
    safety=folder(profile)/safety_name;safety.mkdir();targets={};files=[]
    for rel in incoming['files']:
        path=live_target(profile,rel);targets[rel]=sha(path) if path.is_file() else None
        if path.exists():
            out=safe(safety,rel);out.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,out);files.append(rel)
    base._write_json(safety/'manifest.json',manifest(safety,files,'SAFETY'));validate(safety,'SAFETY')
    marker={'safety':safety_name,'targets':targets};base._write_json(marker_path,marker)
    try:
        for rel in incoming['files']:replace_file(safe(pending,rel),live_target(profile,rel))
        base._validate_pair(profile)
    except Exception:
        rollback(profile,pending,marker,incoming);shutil.rmtree(pending);raise
    shutil.rmtree(pending);return True
