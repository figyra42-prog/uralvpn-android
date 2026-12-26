"""Verify the restored DNS switch and persist its choice across process restart."""
import pathlib
helpers=pathlib.Path('build/scripts/test313/check-ui313.py').read_text().split("pkg='app.uralvpn.next'")[0]
exec(compile(helpers,'ui-helpers','exec'))
pkg='app.uralvpn.next'
screen=pkg+'/com.v2ray.ang.ui.routing.UralRoutingActivity'
title='DNS for direct web connections'
profile='Profile DNS · system DNS as fallback'
system='System DNS'
def open_screen():
    adb('shell','am','force-stop',pkg)
    adb('shell','am','start','-W','-n',screen)
    time.sleep(1)
    find(title,True)
open_screen()
before=ET.tostring(tree(),encoding='unicode')
was_profile=profile in before
tap(title)
expected=system if was_profile else profile
find(expected)
tap('Save',True)
open_screen()
find(expected)
tap(title)
find(profile if was_profile else system)
tap('Save',True)
open_screen()
find(profile if was_profile else system)
print('TEST314 DNS: restored switch saves both directions and survives process restart')
