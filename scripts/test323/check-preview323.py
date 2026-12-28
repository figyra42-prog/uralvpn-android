"""Exercise the local report preview on the root-capable CI emulator; never send it."""
import re
import subprocess
import time
import xml.etree.ElementTree as ET

package = 'app.uralvpn.next'
component = package + '/com.v2ray.ang.ui.support.UralSupportReportActivity'


def adb(*args):
    return subprocess.check_output(['adb', *args], text=True)


def nodes():
    adb('shell', 'uiautomator', 'dump', '/sdcard/report323.xml')
    return list(ET.fromstring(adb('shell', 'cat', '/sdcard/report323.xml')).iter('node'))


def editor():
    for _ in range(10):
        for node in nodes():
            if node.get('class') == 'android.widget.EditText':
                return node
        time.sleep(0.5)
    raise AssertionError('Report editor did not appear')


def tap(node):
    x1, y1, x2, y2 = map(int, re.findall(r'\d+', node.get('bounds', '')))
    adb('shell', 'input', 'tap', str((x1+x2)//2), str((y1+y2)//2))


adb('shell', 'am', 'start', '-W', '-n', component, '--es', 'uralvpn.support.report', 'report323_initial')
assert 'report323_initial' in editor().get('text', '')
tap(editor())
adb('shell', 'input', 'keyevent', 'KEYCODE_MOVE_END')
adb('shell', 'input', 'text', '_edited323')
assert '_edited323' in editor().get('text', '')
# Keep the IME open while scrolling to the last action.
size = re.findall(r'(\d+)x(\d+)', adb('shell', 'wm', 'size'))[-1]
width, height = map(int, size)
def action_visible(visible):
    return any(n.get('text') in ('Send to support', 'Отправить в поддержку') and n.get('bounds') != '[0,0][0,0]' for n in visible)

visible = nodes()
for _ in range(5):
    if action_visible(visible):
        break
    # Start above the keyboard, whose top can be above the screen midpoint.
    keyboard_tops = [int(re.findall(r'\d+', n.get('bounds', ''))[1]) for n in visible
                     if 'inputmethod' in n.get('package', '') and len(re.findall(r'\d+', n.get('bounds', ''))) == 4]
    keyboard_top = min(keyboard_tops, default=int(height * 0.48))
    start = max(120, keyboard_top - 30)
    adb('shell', 'input', 'swipe', str(width//2), str(start), str(width//2), '85', '400')
    visible = nodes()
if not action_visible(visible):
    print('Preview hierarchy:', [n.attrib for n in visible], flush=True)
    print(adb('shell', 'dumpsys', 'input_method'), flush=True)
assert action_visible(visible), 'Primary action inaccessible with IME visible'
adb('shell', 'settings', 'put', 'system', 'accelerometer_rotation', '0')
adb('shell', 'settings', 'put', 'system', 'user_rotation', '1')
time.sleep(2)
assert '_edited323' in editor().get('text', ''), 'Draft lost after rotation'
adb('shell', 'settings', 'put', 'system', 'user_rotation', '0')
adb('shell', 'input', 'keyevent', 'KEYCODE_BACK')
time.sleep(1)
# Back cancels the IME/preview; no external application is selected.
print('Report preview: loaded, edited, action visible with IME, and draft survived rotation')
