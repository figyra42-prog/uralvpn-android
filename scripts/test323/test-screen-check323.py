"""Regression checks: a living process must not hide a failed screen launch."""
import os
import pathlib
import subprocess
import sys
import tempfile

script = pathlib.Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as temporary:
    root = pathlib.Path(temporary)
    commands = root / 'bin'
    commands.mkdir()
    adb = commands / 'adb'
    adb.write_text('''#!/usr/bin/env python3
import os, pathlib, sys
a=sys.argv[1:]; root=pathlib.Path(os.environ['MOCK_STATE']); mode=os.environ['MOCK_MODE']
if a[:1]==['install']:
 if '-r' in a: (root/'updated').touch()
elif a[:4]==['shell','dumpsys','package','app.uralvpn.next']:
 print('versionCode='+('4001322' if (root/'updated').exists() else '4001320')+' targetSdk=37')
 print('  firstInstallTime=2026-12-28 00:00:00')
elif a[:3]==['shell','am','start']:
 component=a[a.index('-n')+1];(root/'screen').write_text(component)
 if mode=='bad-status': print('Status: timeout')
 elif mode=='launch-error': print('Status: ok\\nError type 3')
 else: print('Status: ok')
elif a[:4]==['shell','dumpsys','activity','activities']:
 component=(root/'screen').read_text()
 if mode=='wrong-screen': component='app.uralvpn.next/com.v2ray.ang.ui.UnexpectedActivity'
 print('mTopResumedActivity=ActivityRecord{abc u0 '+component+' t2}')
elif a[:2]==['shell','pidof']:
 if mode!='missing-process': print('1234')
elif a==['root'] and mode=='root-transport-closed': sys.exit(1)
elif a[:3]==['shell','id','-u']: print('2000' if mode=='root-denied' else '0')
elif a[:2]==['logcat','-d'] and mode=='crash': print('FATAL EXCEPTION: main')
''')
    adb.chmod(0o755)
    for name in ['curl', 'sleep']:
        p = commands / name
        p.write_text('#!/bin/sh\nexit 0\n')
        p.chmod(0o755)
    for mode in ['success', 'root-transport-closed', 'root-denied', 'bad-status', 'launch-error', 'wrong-screen', 'missing-process', 'crash']:
        state = root / mode
        state.mkdir()
        env = dict(os.environ, PATH=str(commands)+os.pathsep+os.environ['PATH'],
                   GITHUB_WORKSPACE=str(state), GITHUB_REPOSITORY='fixture/repo',
                   BASELINE_TAG='v1.2.36', BASELINE_VERSION_CODE='4001320', TARGET_VERSION_CODE='4001322',
                   MOCK_STATE=str(state), MOCK_MODE=mode)
        result = subprocess.run(['bash', str(script)], env=env, text=True, capture_output=True)
        assert (result.returncode == 0) == (mode in ['success', 'root-transport-closed']), (mode, result.stdout, result.stderr)
        print('PASS:', mode)
