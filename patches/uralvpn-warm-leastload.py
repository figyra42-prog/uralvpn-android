#!/usr/bin/env python3
"""UralVPN: warm up a leastLoad balancer before the first connection.

The burst observatory starts its first probes when the core starts, but the very
first client connections can arrive before any probe has returned. Xray then sees
no qualified outbound and sends those connections to the balancer fallback route
(for «Автопилот» it is the CDN fallback). This patch makes leastLoad wait briefly
for the first observation of its candidates and then pick a real node.

The wait is done once per core start: the first cold caller waits up to 1.2 s,
other connections queue on the same lock and then use the fresh result or fall
back without waiting again. A quick failed probe (for example, no route yet
after the network changed) is not treated as a complete answer: the warm-up
waits for a healthy candidate until every candidate has been probed or the
deadline expires.
"""
import pathlib
import sys

WAIT_MS = 1200
POLL_MS = 30


def replace_once(text: str, old: str, new: str, what: str) -> str:
    if old not in text:
        raise SystemExit(f"warm leastload: pattern not found: {what}")
    if text.count(old) != 1:
        raise SystemExit(f"warm leastload: pattern is not unique: {what}")
    return text.replace(old, new, 1)


TEST_FILE = r'''package router

import (
	"context"
	"testing"
	"time"

	"github.com/xtls/xray-core/app/observatory"
	"google.golang.org/protobuf/proto"
)

type uralWarmObserver struct {
	started time.Time
	readyAt time.Duration
	status  *observatory.ObservationResult
}

func (o *uralWarmObserver) Start() error      { return nil }
func (o *uralWarmObserver) Close() error      { return nil }

func (o *uralWarmObserver) GetObservation(ctx context.Context) (proto.Message, error) {
	if o.status != nil && time.Since(o.started) >= o.readyAt {
		return o.status, nil
	}
	return &observatory.ObservationResult{}, nil
}

func newUralWarmStrategy(o observatory.Observatory) *LeastLoadStrategy {
	s := NewLeastLoadStrategy(&StrategyLeastLoadConfig{
		Expected:  1,
		MaxRTT:    int64(5 * time.Second),
		Tolerance: 0.15,
		Baselines: []int64{
			int64(120 * time.Millisecond),
			int64(250 * time.Millisecond),
			int64(500 * time.Millisecond),
		},
	})
	s.observer = o
	s.ctx = context.Background()
	return s
}

func TestUralLeastLoadWarmUp(t *testing.T) {
	obs := &uralWarmObserver{
		started: time.Now(),
		readyAt: 180 * time.Millisecond,
		status: &observatory.ObservationResult{Status: []*observatory.OutboundStatus{{
			OutboundTag: "auto",
			Alive:       true,
			Delay:       120,
			HealthPing: &observatory.HealthPingMeasurementResult{
				All:       1,
				Average:   int64(120 * time.Millisecond),
				Deviation: int64(60 * time.Millisecond),
				Min:       int64(120 * time.Millisecond),
				Max:       int64(120 * time.Millisecond),
			},
		}}},
	}
	s := newUralWarmStrategy(obs)
	begin := time.Now()
	tag := s.PickOutbound([]string{"auto", "auto-2"})
	waited := time.Since(begin)
	if tag != "auto" {
		t.Fatalf("expected warm-up to choose observed auto, got %q", tag)
	}
	if waited < 100*time.Millisecond {
		t.Fatalf("expected warm-up to wait for the first observation, returned after %v", waited)
	}
}

func TestUralLeastLoadWarmUpFallsBackAfterObservation(t *testing.T) {
	obs := &uralWarmObserver{
		started: time.Now(),
		status: &observatory.ObservationResult{Status: []*observatory.OutboundStatus{{
			OutboundTag: "auto",
			Alive:       false,
		}}},
	}
	s := newUralWarmStrategy(obs)
	begin := time.Now()
	if tag := s.PickOutbound([]string{"auto"}); tag != "" {
		t.Fatalf("expected empty tag for failed observation, got %q", tag)
	}
	if elapsed := time.Since(begin); elapsed > 200*time.Millisecond {
		t.Fatalf("failed observation must not wait, took %v", elapsed)
	}
}

func TestUralLeastLoadWarmUpWaitsPastFailedCandidate(t *testing.T) {
	obs := &uralWarmObserver{
		started: time.Now(),
		readyAt: 180 * time.Millisecond,
		status: &observatory.ObservationResult{Status: []*observatory.OutboundStatus{
			{OutboundTag: "auto", Alive: false},
			{OutboundTag: "auto-2", Alive: true, Delay: 90,
				HealthPing: &observatory.HealthPingMeasurementResult{
					All: 1, Average: int64(90 * time.Millisecond), Deviation: int64(45 * time.Millisecond),
				}},
		}},
	}
	s := newUralWarmStrategy(obs)
	begin := time.Now()
	tag := s.PickOutbound([]string{"auto", "auto-2"})
	if tag != "auto-2" {
		t.Fatalf("expected warm-up to wait for healthy auto-2, got %q", tag)
	}
	if waited := time.Since(begin); waited < 100*time.Millisecond {
		t.Fatalf("expected warm-up to ignore the failed candidate and wait, returned after %v", waited)
	}
}

func TestUralLeastLoadWarmUpGivesUpOnce(t *testing.T) {
	s := newUralWarmStrategy(&uralWarmObserver{started: time.Now()})
	begin := time.Now()
	if tag := s.PickOutbound([]string{"auto"}); tag != "" {
		t.Fatalf("expected fallback tag while nothing is observed, got %q", tag)
	}
	if waited := time.Since(begin); waited < 1000*time.Millisecond {
		t.Fatalf("expected the first cold connection to wait, waited %v", waited)
	}
	begin = time.Now()
	if tag := s.PickOutbound([]string{"auto"}); tag != "" {
		t.Fatalf("expected fallback tag after the warm-up window, got %q", tag)
	}
	if waited := time.Since(begin); waited > 200*time.Millisecond {
		t.Fatalf("a later cold connection must not wait again, waited %v", waited)
	}
}
'''


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: uralvpn-warm-leastload.py <xray-core-src>")
    router_dir = pathlib.Path(sys.argv[1]) / "app/router"
    path = router_dir / "strategy_leastload.go"
    text = path.read_text(encoding="utf-8")
    if "leastLoadWarmUpWait" in text:
        return
    text = replace_once(
        text,
        """\tmu       sync.Mutex
\tselected string
}""",
        """\tmu       sync.Mutex
\tselected string

\twarmMu    sync.Mutex
\twarmTried bool
}""",
        "strategy struct warm-up fields",
    )
    text = replace_once(
        text,
        """\tqualified := s.getNodes(candidates)
\tif len(qualified) == 0 {
\t\treturn ""
\t}""",
        """\tqualified := s.getNodes(candidates)
\tif len(qualified) == 0 {
\t\t// UralVPN: cold-start warm-up. The burst observatory starts probing when
\t\t// the core starts; hold the first connection briefly for its first result
\t\t// so it goes to a real node instead of the fallback route.
\t\tqualified = s.warmUpQualified(candidates)
\t\tif len(qualified) == 0 {
\t\t\treturn ""
\t\t}
\t}""",
        "PickOutbound cold start",
    )
    text = replace_once(
        text,
        """\tchosen := selects[dice.Roll(len(selects))]
\ts.selected = chosen.Tag
\treturn chosen.Tag
}""",
        f"""\tchosen := selects[dice.Roll(len(selects))]
\ts.selected = chosen.Tag
\treturn chosen.Tag
}}

// UralVPN cold-start warm-up for leastLoad balancers.
const leastLoadWarmUpWait = {WAIT_MS} * time.Millisecond
const leastLoadWarmUpPoll = {POLL_MS} * time.Millisecond

func (s *LeastLoadStrategy) allCandidatesObserved(candidates []string) bool {{
\tif s.observer == nil || len(candidates) == 0 {{
\t\treturn true
\t}}
\tobserveResult, err := s.observer.GetObservation(s.ctx)
\tif err != nil {{
\t\treturn true
\t}}
\tresults, ok := observeResult.(*observatory.ObservationResult)
\tif !ok {{
\t\treturn true
\t}}
\tseen := make(map[string]bool, len(candidates))
\tfor _, v := range results.Status {{
\t\tif slices.Contains(candidates, v.OutboundTag) {{
\t\t\tseen[v.OutboundTag] = true
\t\t}}
\t}}
\treturn len(seen) >= len(candidates)
}}

func (s *LeastLoadStrategy) warmUpQualified(candidates []string) []*node {{
\ts.warmMu.Lock()
\tdefer s.warmMu.Unlock()
\tif qualified := s.getNodes(candidates); len(qualified) > 0 {{
\t\treturn qualified
\t}}
\tif s.warmTried || s.allCandidatesObserved(candidates) {{
\t\treturn nil
\t}}
\ts.warmTried = true
\tdeadline := time.Now().Add(leastLoadWarmUpWait)
\tfor time.Now().Before(deadline) {{
\t\ttime.Sleep(leastLoadWarmUpPoll)
\t\tif qualified := s.getNodes(candidates); len(qualified) > 0 {{
\t\t\treturn qualified
\t\t}}
\t\tif s.allCandidatesObserved(candidates) {{
\t\t\treturn nil
\t\t}}
\t}}
\treturn nil
}}""",
        "PickOutbound tail",
    )
    path.write_text(text, encoding="utf-8")
    test_path = router_dir / "ural_warm_leastload_test.go"
    test_path.write_text(TEST_FILE, encoding="utf-8")
    print("warm leastload: patched", path, "and", test_path)


if __name__ == "__main__":
    main()
