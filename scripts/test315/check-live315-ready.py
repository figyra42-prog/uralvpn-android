"""Exercise the saved rule while VPN keeps running and MainActivity is not resumed."""
import pathlib,sys,time,xml.etree.ElementTree as ET,re
helpers=pathlib.Path('build/scripts/test313/check-ui313.py').read_text().split("pkg='app.uralvpn.next'")[0]
exec(compile(helpers,'ui-helpers','exec'))
pkg='app.uralvpn.next'
adb('shell','am','start','-W','-n',pkg+'/com.v2ray.ang.ui.routing.UralRulesActivity')
time.sleep(1)
find('Fixture selected app',True)
root=tree();parents={child:parent for parent in root.iter() for child in parent}
node=nodes('Fixture selected app',root)[0]
while node in parents:
    node=parents[node]
    controls=[n for n in node.iter('node') if n.get('checkable')=='true']
    if controls:break
else:raise AssertionError('App rule checkbox not found')
checkbox=controls[0]
assert checkbox.get('checked')=='true','Fixture rule was not enabled'
adb('logcat','-c')
tap_node(checkbox)
if '--expect-stale' not in sys.argv:
    # Restart is asynchronous. Wait for the new native core, not a fixed delay
    # that can query an old connection while Android is still rebuilding TUN.
    for _ in range(20):
        restart_log=adb('logcat','-d','-s','GoLog:I','*:S')
        if 'Starting core successfully' in restart_log:break
        time.sleep(0.5)
    else:raise AssertionError('Saved rule did not restart running core: '+adb('logcat','-d','-t','150'))
    print('PASS: saved rule restarted native core without visiting main screen')
adb('shell','am','force-stop','app.uralvpn.ruleprobe')
# Open the other app directly, without returning to MainActivity/settings result callback.
adb('logcat','-c')
adb('shell','am','start','-W','-n','app.uralvpn.ruleprobe/com.uralvpn.fixture.ProbeActivity','--es','expected','MAIN','--es','kind','fake-http')
for _ in range(15):
    output=adb('logcat','-d','-s','URAL314_PROBE:I','*:S')
    if 'expected=MAIN actual=RULE' in output:
        if '--expect-stale' in sys.argv:
            print('REPRODUCED: persisted app rule disabled, but live VPN still sends app through RULE until returning to main screen or reconnecting')
            sys.exit(0)
        raise AssertionError('Live rule change did not reach running VPN: '+output)
    if 'PASS app.uralvpn.ruleprobe EXIT=MAIN' in output:
        assert '--expect-stale' not in sys.argv,'Baseline unexpectedly applies live rules already'
        print('PASS: disabling rule updates actual running VPN without visiting main screen')
        sys.exit(0)
    if 'FAIL ' in output:raise AssertionError(output)
    time.sleep(1)
raise AssertionError('No companion route result: '+output)
