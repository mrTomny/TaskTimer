"""Deterministic offline V4 checks. Live cloud/manual scripts are never collected."""
from __future__ import annotations
import ast
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--report',type=Path,default=Path('reports/test_results.json'))
    parser.add_argument('--core-only',action='store_true')
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[1]
    report=args.report.resolve()
    report.parent.mkdir(parents=True,exist_ok=True)
    errors=[];count=0
    for file in root.rglob('*.py'):
        if any(p.startswith('.') or p in ('build','dist','updates','source_history') for p in file.relative_to(root).parts):continue
        try:ast.parse(file.read_text(encoding='utf-8-sig'));count+=1
        except (SyntaxError,UnicodeError) as exc:errors.append({'file':str(file.relative_to(root)),'error':str(exc)})
    suites=[root/'tests_core']
    if not args.core_only:
        suites+=sorted(p for p in root.glob('*/tests') if p.parent.name not in ('tests_core','tests') and any(p.glob('test_*.py')))
    # Shared regression contracts are retained; live diagnostics and cloud
    # scripts are deliberately not collected by this offline command.
    named_suites=[(s.parent.name if s.name=='tests' else s.name,[s]) for s in suites]
    if not args.core_only:
        shared=sorted((root/'tests').glob('test_*.py'))+[root/'test_logic.py']
        named_suites.append(('shared_contracts',shared))
    results=[]
    with tempfile.TemporaryDirectory(prefix='TaskTimer4-offline-checks-') as temporary:
        for name,paths in named_suites:
            junit=report.parent/(name+'.xml')
            logfile=report.parent/(name+'.log')
            env={**os.environ,'APPDATA':temporary,'PYTEST_DISABLE_PLUGIN_AUTOLOAD':'1','PYTHONDONTWRITEBYTECODE':'1'}
            if sys.platform!='win32':env['QT_QPA_PLATFORM']='offscreen'
            command=[sys.executable,'-B','-m','pytest','-q','-p','no:cacheprovider',
                     '--rootdir='+str(root),'--import-mode=importlib',
                     *[str(p) for p in paths],'--junitxml='+str(junit)]
            begin=time.monotonic()
            try:
                process=subprocess.run(command,cwd=root,env=env,capture_output=True,text=True,timeout=120)
                logfile.write_text(process.stdout+process.stderr,encoding='utf-8')
                result={'suite':name,'returncode':process.returncode,'seconds':round(time.monotonic()-begin,3),'log':logfile.name,'junit':junit.name}
            except subprocess.TimeoutExpired:
                result={'suite':name,'returncode':124,'error':'timeout after 120 seconds'}
            results.append(result)
            print(('PASS ' if result['returncode']==0 else 'FAIL ')+name,flush=True)
    payload={'python':sys.version,'platform':sys.platform,'syntax_files':count,'syntax_errors':errors,'suites':results,
             'live_cloud':'NOT RUN: explicit TEST account authorization required','windows_exe':'NOT RUN in this check'}
    report.write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Report: '+str(report))
    return int(bool(errors) or any(r['returncode'] for r in results))


if __name__=='__main__':raise SystemExit(main())
