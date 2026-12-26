"""Exercise the drawer shortcut, its guide, and keyboard/D-pad activation."""
import pathlib,time
helpers=pathlib.Path('build/scripts/test313/check-ui313.py').read_text().split("pkg='app.uralvpn.next'")[0]
exec(compile(helpers,'ui-helpers','exec'))
pkg='app.uralvpn.next'
label='Apps and locations'
help_text='Choose a VPN location for selected apps, independently of the main connection. Tap +, add an application rule, select apps, then choose the primary location and up to two backups.'
def open_drawer():
    adb('shell','am','start','-W','-f','0x10008000','-n',pkg+'/com.v2ray.ang.ui.main.MainActivity')
    tap('Menu')
    find(label)
def assert_destination():
    root=tree()
    assert any(help_text in n.get('text','') for n in root.iter('node')), 'App location guide missing: '+ET.tostring(root,encoding='unicode')
    find('Picker313',True)
    print('PASS app locations: guide and existing saved app rule visible')
open_drawer()
tap(label)
assert_destination()
for direction,activation in [('KEYCODE_TAB','KEYCODE_ENTER'),('KEYCODE_DPAD_DOWN','KEYCODE_DPAD_CENTER')]:
    open_drawer()
    if direction == 'KEYCODE_DPAD_DOWN':
        # The drawer was opened with touch on a phone emulator. Enter keyboard
        # focus mode before checking directional traversal and D-pad activation.
        adb('shell','input','keyevent','KEYCODE_TAB')
    for _ in range(16):
        root=tree()
        focused=[n for n in root.iter('node') if n.get('focused')=='true']
        if any(any(c.get('text')==label or c.get('content-desc')==label for c in n.iter('node')) for n in focused):break
        adb('shell','input','keyevent',direction)
    else:raise AssertionError('Drawer app locations not reachable using '+direction+'\n'+ET.tostring(root,encoding='unicode'))
    adb('shell','input','keyevent',activation)
    assert_destination()
    print('PASS app locations: '+direction+' focus and '+activation+' activation')
print('PASS new drawer shortcut: touch, keyboard, D-pad, guide, existing rule preserved')
