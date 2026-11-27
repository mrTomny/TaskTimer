"""Check a built onedir bundle on its build OS; never a clean-Windows claim."""
from __future__ import annotations
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile


def tree_hashes(root):
    return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--bundle',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    bundle=args.bundle.resolve();output=args.output.resolve();output.parent.mkdir(parents=True,exist_ok=True)
    result={'platform':sys.platform,'bundle':'TaskTimer','clean_windows_vm':'NOT TESTED','status':'FAIL','steps':[]}
    try:
        with tempfile.TemporaryDirectory(prefix='TaskTimer4 Frozen Проверка ') as tmp:
            base=Path(tmp);copy=base/'Приложение с пробелами';shutil.copytree(bundle,copy,symlinks=True)
            executable=copy/('TaskTimer.exe' if sys.platform=='win32' else 'TaskTimer')
            internal=copy/'_internal'
            for item in ['LICENSE','COPYRIGHT.md','THIRD_PARTY_NOTICES.md','SOURCE_CODE.md','licenses/BUILD_LICENSE_REPORT.json','licenses/CHRONA_MODELS.md']:
                if not (copy/item).is_file():raise RuntimeError('Missing distribution notice: '+item)
            license_report=json.loads((copy/'licenses/BUILD_LICENSE_REPORT.json').read_text(encoding='utf-8'))
            if license_report.get('status') not in ('REVIEW_REQUIRED','OWNER_REVIEW_RECORDED'):
                raise RuntimeError('Invalid distribution license report')
            result['license_review']=license_report['status']
            for path,digest in license_report['inventory']['notice_hashes'].items():
                notice=copy/'licenses'/path
                if not notice.is_file() or hashlib.sha256(notice.read_bytes()).hexdigest()!=digest:
                    raise RuntimeError('Missing or changed original notice: '+path)
            result['steps'].append('Distribution notices and collected notice hashes verified')
            if not executable.is_file():raise RuntimeError('Frozen entry point missing')
            for item in ['tasktimer-v4-runtime.json','assets/tasktimer4_mark.png','unified_v4/assets/TaskTimer4.ico',
                         'unified_v4/assets/TaskTimer4-brand-master.png','unified_v4/assets/TaskTimer4-logo.png',
                         'unified_v4/assets/TaskTimer4-brand.json',
                         'visual_prototype_v4/assets/approved_mark.png','visual_calendar_v4/assets/approved_mark.png',
                         'visual_analytics_v4/assets/approved_mark.png','visual_athena_v4/assets/approved_mark.png',
                         'visual_settings_v4/assets/approved_mark.png',
                         'mini_players_v4/assets/crystal_live_compact_backdrop.png',
                         'mini_players_v4/assets/crystal_live_expanded_backdrop.png',
                         'mini_players_v4/assets/athena_orb.png','mini_players_v4/assets/athena_capsule.png',
                         'mini_players_v4/assets/athena_overview.png','mini_players_v4/assets/athena_dialog.png',
                         'mini_players_v4/assets/athena_avatar.png','mini_players_v4/assets/athena_cold_identity.json',
                         'unified_v4/update_installer.ps1',
                         'certifi/cacert.pem']:
                if not (internal/item).is_file():raise RuntimeError('Missing bundled resource: '+item)
            platform_plugin='qwindows.dll' if sys.platform=='win32' else 'libqoffscreen.so'
            if not list(internal.rglob(platform_plugin)):raise RuntimeError('Qt platform plugin missing')
            result['steps'].append('Required artwork, certificate and Qt plugin present')
            before=tree_hashes(copy)
            appdata=base/'Профиль TEST';appdata.mkdir()
            env={**os.environ,'APPDATA':str(appdata)}
            for key in ['PYTHONPATH','PYTHONHOME','QT_PLUGIN_PATH','QML2_IMPORT_PATH']:env.pop(key,None)
            if sys.platform=='win32':
                system=Path(os.environ.get('SystemRoot','C:/Windows'))
                env['PATH']=os.pathsep.join([str(system/'System32'),str(system)])
            else:
                env['QT_QPA_PLATFORM']='offscreen';env['PATH']='/usr/bin:/bin'
            for attempt in range(2):
                process=subprocess.run([str(executable),'--test','--smoke-test'],cwd=base,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=45)
                if process.returncode:
                    result['process_error']=((process.stdout or '')+(process.stderr or ''))[-4000:]
                    raise RuntimeError('Frozen app exited with code '+str(process.returncode))
                profile=appdata/'TaskTimer_TestSandbox'
                with closing(sqlite3.connect(profile/'tasks_test.db')) as db:
                    if db.execute('PRAGMA integrity_check').fetchone()!=('ok',):raise RuntimeError('Frozen profile database integrity failed')
                    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='v4_change_journal'").fetchone():raise RuntimeError('Frozen core schema absent')
                if not (profile/'settings_test.json').is_file():raise RuntimeError('Frozen settings not saved')
            if before!=tree_hashes(copy):raise RuntimeError('Application wrote into its binary/resource directory')
            result['steps']+=['Two successful starts/exits with persistent isolated profile',
                              'Unicode/spaces in install and profile paths; unrelated cwd',
                              'Python and global Qt environment removed from subprocess lookup',
                              'Binary/resource tree unchanged after execution']
            result['executable_sha256']=hashlib.sha256(executable.read_bytes()).hexdigest()
            result['status']='PASS'
    except Exception as exc:
        result['error']=type(exc).__name__+': '+str(exc)
    output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False,indent=2))
    return int(result['status']!='PASS')


if __name__=='__main__':raise SystemExit(main())
