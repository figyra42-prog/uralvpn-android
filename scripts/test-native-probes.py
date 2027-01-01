"""Run the actual probe/HTTP sources without Android-only gomobile asset glue."""
import pathlib
import shutil
import subprocess
import tempfile

root = pathlib.Path.cwd()
with tempfile.TemporaryDirectory(prefix="probe-tests-", dir=root) as temporary:
    target = pathlib.Path(temporary)
    for name in ("libv2ray_ping.go", "libv2ray_ping_test.go", "libv2ray_utils.go"):
        shutil.copyfile(root / name, target / name)
    # libv2ray_utils.go also declares traffic methods on the mobile controller.
    # Probe tests do not call those methods; keep only their two receiver fields.
    (target / "controller_test.go").write_text('''package libv2ray
import (
    "context"
    "sync"
    core "github.com/xtls/xray-core/core"
    corestats "github.com/xtls/xray-core/app/stats"
)
var coreInitMu sync.Mutex
type CoreController struct {
    mu           sync.Mutex
    instance     *core.Instance
    stats        *corestats.Instance
    probeContext context.Context
    probes       sync.WaitGroup
}
''')
    subprocess.run(["go", "test", "-race", "-ldflags=-checklinkname=0", "-count=1", "-timeout", "90s", "-v", "."],
                   cwd=target, check=True)
