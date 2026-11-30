"""Opt-in harness for historical manual cloud scripts, never the default suite."""
import atexit
import os
from pathlib import Path
import shutil
import sys
import tempfile


def configure_live_test():
    if os.environ.get('TASKTIMER_ALLOW_LIVE_CLOUD_TESTS')!='1':
        raise SystemExit('Live cloud script disabled. Use an explicitly authorized TEST account only.')
    if not os.environ.get('TASKTIMER_TEST_CLOUD_URL') or not os.environ.get('TASKTIMER_TEST_DEVICE_TOKEN'):
        raise SystemExit('Explicit TEST URL and TEST device token are required; no defaults.')
    folder=tempfile.TemporaryDirectory(prefix='TaskTimerCloudTestRun-')
    atexit.register(folder.cleanup)
    os.environ['APPDATA']=folder.name
    profile=Path(folder.name)/'TaskTimer_TestSandbox';profile.mkdir()
    if '--test' not in sys.argv:sys.argv.append('--test')
    os.environ['TASKTIMER_TEST_PROFILE']=str(profile)
    # Only a user-supplied copy is imported; original bytes are never modified.
    source=os.environ.get('TASKTIMER_TEST_DB_COPY')
    settings=os.environ.get('TASKTIMER_TEST_SETTINGS_COPY')
    if source:
        shutil.copy2(source,profile/'tasks_test.db')
    if settings:
        shutil.copy2(settings,profile/'settings_test.json')
    return folder
