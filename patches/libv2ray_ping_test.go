package libv2ray

import (
	"context"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"net/http/httptrace"
	"net/http/httptest"
	"strings"
	"sync/atomic"
	"testing"
	"time"

	corenet "github.com/xtls/xray-core/common/net"
	core "github.com/xtls/xray-core/core"
	"github.com/xtls/xray-core/features/dns"
	"github.com/xtls/xray-core/transport/internet"
	_ "github.com/xtls/xray-core/main/distro/all"
)

func probeTestConfig(ip string) string {
	return fmt.Sprintf(`{"log":{"loglevel":"none"},"dns":{"hosts":{"probe.ural.test":%q},"servers":[]},"outbounds":[{"tag":"proxy","protocol":"freedom","streamSettings":{"sockopt":{"domainStrategy":"UseIP"}}}]}`, ip)
}

func newProbeTestCore(t *testing.T, ip string) *core.Instance {
	t.Helper()
	inst, err := buildCore(probeTestConfig(ip))
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() {
		if inst.IsRunning() {
			_ = inst.Close()
		}
	})
	return inst
}

func TestProbeKeepsConfiguredDNS(t *testing.T) {
	inst := newProbeTestCore(t, "203.0.113.7")
	client, ok := inst.GetFeature(dns.ClientType()).(dns.Client)
	if !ok {
		t.Fatal("probe lost its DNS client")
	}
	ips, _, err := client.LookupIP("probe.ural.test", dns.IPOption{IPv4Enable: true})
	if err != nil || len(ips) != 1 || !ips[0].Equal(net.ParseIP("203.0.113.7")) {
		t.Fatalf("configured endpoint host was lost: %v, %v", ips, err)
	}
}

func TestProbeDoesNotReplaceAnotherInstancesDNS(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		_, _ = io.WriteString(w, "own DNS")
	}))
	defer server.Close()
	first := newProbeTestCore(t, "127.0.0.1")
	second := newProbeTestCore(t, "127.0.0.2")
	transport := &http.Transport{
		DisableKeepAlives: true,
		DialContext: func(ctx context.Context, network, address string) (net.Conn, error) {
			destination, err := corenet.ParseDestination(network + ":" + address)
			if err != nil {
				return nil, err
			}
			return core.Dial(ctx, first, destination)
		},
	}
	defer transport.CloseIdleConnections()
	client := &http.Client{Transport: transport, Timeout: 3 * time.Second}
	url := strings.Replace(server.URL, "127.0.0.1", "probe.ural.test", 1)
	check := func() {
		t.Helper()
		response, err := client.Get(url)
		if err != nil {
			t.Fatalf("second instance replaced first instance's DNS: %v", err)
		}
		body, err := io.ReadAll(response.Body)
		_ = response.Body.Close()
		if err != nil || string(body) != "own DNS" {
			t.Fatalf("unexpected probe response: %q, %v", body, err)
		}
	}
	check()
	_ = second.Close()
	check()
}

func TestProbeURLCannotBypassAnUnavailableOutbound(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		w.WriteHeader(http.StatusNoContent)
	}))
	defer server.Close()
	configuration := `{"log":{"loglevel":"none"},"outbounds":[{"tag":"proxy","protocol":"blackhole"},{"tag":"direct","protocol":"freedom"}],"routing":{"rules":[{"type":"field","network":"tcp","outboundTag":"direct"}]}}`
	inst, err := buildCore(configuration)
	if err != nil {
		t.Fatal(err)
	}
	defer inst.Close()
	transport := &http.Transport{DialContext: func(ctx context.Context, network, address string) (net.Conn, error) {
		destination, err := corenet.ParseDestination(network + ":" + address)
		if err != nil {
			return nil, err
		}
		return core.Dial(probeOutboundContext(ctx, inst), inst, destination)
	}}
	defer transport.CloseIdleConnections()
	client := &http.Client{Transport: transport, Timeout: 500 * time.Millisecond}
	response, err := client.Get(server.URL)
	if err == nil {
		response.Body.Close()
		t.Fatal("probe bypassed the unavailable outbound through a direct rule")
	}
}

func TestProbeBuildsConfigWithBalancer(t *testing.T) {
	configuration := `{
	  "log":{"loglevel":"none"},
	  "outbounds":[
	    {"tag":"proxy","protocol":"blackhole"},
	    {"tag":"auto-1","protocol":"freedom","settings":{}},
	    {"tag":"auto-2","protocol":"freedom","settings":{}}
	  ],
	  "routing":{
	    "rules":[{"type":"field","network":"tcp,udp","balancerTag":"bal"}],
	    "balancers":[{"tag":"bal","selector":["auto"],"strategy":{"type":"leastLoad","settings":{"maxRTT":"5s","expected":1,"baselines":["120ms","250ms"],"tolerance":0.15}}}]
	  },
	  "burstObservatory":{"subjectSelector":["auto"],"pingConfig":{"destination":"http://www.gstatic.com/generate_204","interval":"10s","sampling":2,"timeout":"5s"}}
	}`
	inst, err := buildCore(configuration)
	if err != nil {
		t.Fatalf("balancer config must build with its observatory: %v", err)
	}
	_ = inst.Close()
}

func TestProbeLateBuildIsClosedAndRetainsItsConcurrencySlot(t *testing.T) {
	inst := newProbeTestCore(t, "127.0.0.1")
	gate := make(chan struct{})
	started := make(chan struct{})
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	result := make(chan error, 1)
	go func() {
		_, err := buildProbeCore(ctx, "", func(string) (*core.Instance, error) {
			close(started)
			<-gate
			return inst, nil
		})
		result <- err
	}()
	<-started
	cancel()
	err := <-result
	if !errors.Is(err, context.Canceled) {
		close(gate)
		t.Fatalf("expected timeout, got %v", err)
	}
	if len(buildSem) != 1 {
		close(gate)
		t.Fatal("timeout released a slot while its builder was still running")
	}
	close(gate)
	deadline := time.Now().Add(2 * time.Second)
	for (inst.IsRunning() || len(buildSem) != 0) && time.Now().Before(deadline) {
		time.Sleep(time.Millisecond)
	}
	if inst.IsRunning() || len(buildSem) != 0 {
		t.Fatal("late build was abandoned without closing its instance")
	}
}

func TestProbeBuildQueueHasADeadline(t *testing.T) {
	for i := 0; i < cap(buildSem); i++ {
		buildSem <- struct{}{}
	}
	defer func() {
		for i := 0; i < cap(buildSem); i++ {
			<-buildSem
		}
	}()
	var called atomic.Bool
	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Millisecond)
	defer cancel()
	_, err := buildProbeCore(ctx, "", func(string) (*core.Instance, error) {
		called.Store(true)
		return nil, nil
	})
	if !errors.Is(err, context.DeadlineExceeded) || called.Load() {
		t.Fatalf("queue deadline was ignored: called=%v, err=%v", called.Load(), err)
	}
}

func TestProbeJanitorClosesBothCachesButKeepsReferencedCore(t *testing.T) {
	regular := newProbeTestCore(t, "127.0.0.1")
	routing := newProbeTestCore(t, "127.0.0.1")
	active := newProbeTestCore(t, "127.0.0.1")
	old := time.Now().Add(-coreIdleTimeout - time.Second)
	coreCacheMu.Lock()
	coreCache["test-expired"] = &coreCacheEntry{inst: regular, last: old}
	coreCacheMu.Unlock()
	routingCoreMu.Lock()
	routingCoreCache["test-expired-routing"] = &coreCacheEntry{inst: routing, last: old}
	routingCoreCache["test-active-routing"] = &coreCacheEntry{inst: active, last: old, refs: 1}
	routingCoreMu.Unlock()
	t.Cleanup(func() {
		coreCacheMu.Lock()
		delete(coreCache, "test-expired")
		coreCacheMu.Unlock()
		routingCoreMu.Lock()
		delete(routingCoreCache, "test-expired-routing")
		delete(routingCoreCache, "test-active-routing")
		routingCoreMu.Unlock()
	})
	reapIdleCores()
	if regular.IsRunning() || routing.IsRunning() {
		t.Fatal("janitor left an expired probe core running")
	}
	if !active.IsRunning() {
		t.Fatal("janitor closed a core still used by a probe")
	}
}

func TestTransferProbeRejectsShortBody(t *testing.T) {
    if readProbeBody(strings.NewReader("short"), 32768) == nil { t.Fatal("short body accepted") }
    if err := readProbeBody(strings.NewReader(strings.Repeat("a",32768)),32768); err != nil { t.Fatal(err) }
}

func TestSystemDialTracePreservesCallerCallbacks(t *testing.T) {
    listener, err := net.Listen("tcp4", "127.0.0.1:0")
    if err != nil { t.Fatal(err) }
    defer listener.Close()
    var starts atomic.Int32
    ctx := httptrace.WithClientTrace(context.Background(), &httptrace.ClientTrace{
        ConnectStart: func(network, addr string) { starts.Add(1) },
    })
    dest := corenet.TCPDestination(corenet.IPAddress(net.ParseIP("127.0.0.1")), corenet.Port(listener.Addr().(*net.TCPAddr).Port))
    conn, err := (&internet.DefaultSystemDialer{}).Dial(ctx, nil, dest, nil)
    if err != nil { t.Fatal(err) }
    defer conn.Close()
    if starts.Load() != 1 { t.Fatalf("existing callback invoked %d times", starts.Load()) }
}
