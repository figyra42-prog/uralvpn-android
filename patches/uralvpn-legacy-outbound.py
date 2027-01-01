"""Add compatibility for legacy vnext/servers outbound settings to Xray 26.12+."""
import pathlib
import shutil
import sys

root = pathlib.Path(sys.argv[1])
here = pathlib.Path(__file__).resolve().parent
conf = root / "infra" / "conf"
shutil.copy(here / "ural_legacy_outbound.go", conf / "ural_legacy_outbound.go")
shutil.copy(here / "ural_legacy_outbound_test.go", conf / "ural_legacy_outbound_test.go")

xray_go = conf / "xray.go"
s = xray_go.read_text()
old = '''\tsettings := []byte("{}")
\tif c.Settings != nil {
\t\tsettings = ([]byte)(*c.Settings)
\t}
\trawConfig, err := outboundConfigLoader.LoadWithID(settings, c.Protocol)
'''
new = '''\tsettings := []byte("{}")
\tif c.Settings != nil {
\t\tsettings = ([]byte)(*c.Settings)
\t}
\tsettings = uralMigrateLegacyOutboundSettings(c.Protocol, settings)
\trawConfig, err := outboundConfigLoader.LoadWithID(settings, c.Protocol)
'''
assert old in s, "xray.go outbound settings anchor not found"
s = s.replace(old, new, 1)
xray_go.write_text(s)
print("legacy outbound settings compatibility installed")
