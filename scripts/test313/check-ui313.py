"""Exercise the shipped rule editor and existing app picker on an Android emulator."""
import pathlib, re, subprocess, time, xml.etree.ElementTree as ET

def adb(*args):
    return subprocess.check_output(['adb', *args], text=True, timeout=25)

def tree():
    adb('shell', 'uiautomator', 'dump', '/sdcard/ural312-window.xml')
    return ET.fromstring(adb('shell', 'cat', '/sdcard/ural312-window.xml'))

def nodes(label, root=None):
    return [n for n in (root if root is not None else tree()).iter('node')
            if n.get('text') == label or n.get('content-desc') == label]

def bounds(node):
    return list(map(int, re.findall(r'\d+', node.get('bounds'))))

def tap_node(node):
    x1,y1,x2,y2=bounds(node)
    adb('shell', 'input', 'tap', str((x1+x2)//2), str((y1+y2)//2))
    time.sleep(.5)

def find(label, scroll=False):
    for i in range(8 if scroll else 4):
        found=nodes(label)
        if found:return found[0]
        if scroll:
            size=list(map(int,re.findall(r'(\d+)x(\d+)', adb('shell','wm','size'))[-1]))
            w,h=size
            adb('shell','input','swipe',str(w//2),str(h*3//4),str(w//2),str(h//3),'350')
        time.sleep(.5)
    raise AssertionError('Missing UI node: '+label+'\n'+ET.tostring(tree(),encoding='unicode'))

def tap(label, scroll=False):tap_node(find(label, scroll))

def hide_keyboard():
    state=adb('shell','dumpsys','input_method')
    if 'mInputShown=true' in state or 'mIsInputViewShown=true' in state:
        adb('shell','input','keyevent','4')
        time.sleep(.5)

def enabled(label):
    root=tree()
    parents={c:p for p in root.iter() for c in p}
    n=nodes(label,root)[0]
    while True:
        if n.get('enabled')=='false':return False
        if n.get('clickable')=='true':return True
        if n not in parents:return True
        n=parents[n]

def checked_control(label):
    root=tree()
    parents={c:p for p in root.iter() for c in p}
    matches=[n for n in root.iter('node') if n.get('content-desc')==label]
    if not matches:return False
    n=matches[0]
    while True:
        controls=[c for c in n.iter('node') if c.get('checkable')=='true']
        if controls:return controls[0].get('checked')=='true'
        if n not in parents:return False
        n=parents[n]

pkg='app.uralvpn.next' 
adb('root')
adb('wait-for-device')
adb('shell','wm','size','720x1600')
adb('shell','wm','density','320')
adb('shell','am','force-stop',pkg)
adb('shell','am','start','-W','-n',pkg+'/com.v2ray.ang.ui.routing.UralRulesActivity')
time.sleep(2)
tap('Add rule')
tap('Custom rule')
# The first editable control is the rule name.
edit=next(n for n in tree().iter('node') if n.get('class')=='android.widget.EditText')
tap_node(edit)
adb('shell','input','text','Picker313')
hide_keyboard()
tap('Domains and sites', True)
tap('Applications')
tap('Choose applications')
tap('Search')
adb('shell','input','text','com.android.settings')
hide_keyboard()
time.sleep(1)
tap('com.android.settings')
# Confirm the picker retains its selection during activity recreation.
adb('shell','settings','put','system','accelerometer_rotation','0')
adb('shell','settings','put','system','user_rotation','1')
time.sleep(2)
assert any(n.get('checked')=='true' for n in tree().iter('node')), 'Picker selection lost on rotation'
adb('shell','settings','put','system','user_rotation','0')
time.sleep(1)
tap('Back')  # close the search field
tap('Back')  # finish the picker and return its selection
time.sleep(1)
find('Selected: 1')
assert 'com.android.settings' in ET.tostring(tree(), encoding='unicode')
assert not enabled('Save'), 'routeOnly missing must prevent save'
# The switch has a localized accessible name, unlike the explanatory label.
find('Enable routeOnly', True)
switch=next(n for n in tree().iter('node') if n.get('content-desc')=='Enable routeOnly')
tap_node(switch)
for _ in range(12):
    if enabled('Save'):break
    time.sleep(.5)
assert enabled('Save'), 'routeOnly did not enable app-rule saving'
tap('Save')
find('Picker313', True)
adb('shell','am','force-stop',pkg)
adb('shell','am','start','-W','-n',pkg+'/com.v2ray.ang.ui.routing.UralRulesActivity')
time.sleep(1)
find('Picker313', True)
# Find the overflow action in the same card as the saved rule.
root=tree()
parents={c:p for p in root.iter() for c in p}
node=nodes('Picker313',root)[0]
while node in parents:
    node=parents[node]
    actions=[n for n in node.iter('node') if n.get('content-desc') and 'More' in n.get('content-desc')]
    if actions:
        tap_node(actions[0]);break
else:raise AssertionError('Saved rule has no menu')
tap('Edit')
find('Selected: 1')
for _ in range(8):
    if checked_control('Enable routeOnly'):break
    time.sleep(.5)
assert checked_control('Enable routeOnly'), 'routeOnly was not restored: '+ET.tostring(tree(),encoding='unicode')
assert enabled('Save'), 'Reopened app rule must remain valid'
print('TEST313: routeOnly and saved application rule restored after process restart')
tap('Choose applications')
tap('Search')
adb('shell','input','text','com.android.settings')
hide_keyboard()
time.sleep(1)
assert any(n.get('checked')=='true' for n in tree().iter('node')), 'Saved packages were not passed back to picker'
print('TEST313: app list, search, selection, rotation, routeOnly gate, save and reopen passed')
