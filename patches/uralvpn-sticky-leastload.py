#!/usr/bin/env python3
"""UralVPN: make Xray leastLoad keep the selected outbound while it stays healthy.

The autopilot template uses leastLoad with empty baselines and expected=1. Xray still
re-evaluates the best node on every burstObservatory update (currently every 10 s), so
the selected node can change while it is still working. This patch keeps the current
node as long as it remains qualified (alive, within maxRTT and tolerance); a new node
is chosen only when the current one drops out or is no longer qualified.
"""
import pathlib
import sys


def replace_once(text: str, old: str, new: str, what: str) -> str:
    if old not in text:
        raise SystemExit(f"sticky leastload: pattern not found: {what}")
    if text.count(old) != 1:
        raise SystemExit(f"sticky leastload: pattern is not unique: {what}")
    return text.replace(old, new, 1)


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: uralvpn-sticky-leastload.py <xray-core-src>")
    path = pathlib.Path(sys.argv[1]) / "app/router/strategy_leastload.go"
    text = path.read_text(encoding="utf-8")
    if "mu       sync.Mutex" in text and "s.selected" in text:
        return
    text = replace_once(
        text,
        '\t"sort"\n\t"time"',
        '\t"sort"\n\t"sync"\n\t"time"',
        "sync import",
    )
    text = replace_once(
        text,
        """type LeastLoadStrategy struct {
\tsettings *StrategyLeastLoadConfig
\tcosts    *WeightManager

\tobserver observatory.Observatory

\tctx context.Context
}""",
        """type LeastLoadStrategy struct {
\tsettings *StrategyLeastLoadConfig
\tcosts    *WeightManager

\tobserver observatory.Observatory

\tctx context.Context

\tmu       sync.Mutex
\tselected string
}""",
        "strategy struct",
    )
    text = replace_once(
        text,
        """func (s *LeastLoadStrategy) PickOutbound(candidates []string) string {
\tselects := s.pickOutbounds(candidates)
\tcount := len(selects)
\tif count == 0 {
\t\t// goes to fallbackTag
\t\treturn ""
\t}
\treturn selects[dice.Roll(count)].Tag
}""",
        """func (s *LeastLoadStrategy) PickOutbound(candidates []string) string {
\t// UralVPN: keep the current node while it remains qualified. Xray normally
\t// re-sorts all nodes every time the observatory refreshes, which changes the
\t// autopilot exit IP every few seconds even though the node is healthy.
\tqualified := s.getNodes(candidates)
\tif len(qualified) == 0 {
\t\treturn ""
\t}
\ts.mu.Lock()
\tdefer s.mu.Unlock()
\tif s.selected != "" {
\t\tfor _, node := range qualified {
\t\t\tif node.Tag == s.selected {
\t\t\t\treturn s.selected
\t\t\t}
\t\t}
\t}
\tselects := s.selectLeastLoad(qualified)
\tif len(selects) == 0 {
\t\t// goes to fallbackTag
\t\treturn ""
\t}
\tchosen := selects[dice.Roll(len(selects))]
\ts.selected = chosen.Tag
\treturn chosen.Tag
}""",
        "PickOutbound",
    )
    path.write_text(text, encoding="utf-8")
    print("sticky leastload: patched", path)


if __name__ == "__main__":
    main()
