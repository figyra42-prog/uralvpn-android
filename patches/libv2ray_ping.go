package libv2ray

import (
	"context"
	"crypto/sha256"
	"crypto/tls"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"net"
	"net/http"
	neturl "net/url"
	"strings"
	"sync"
	"time"

	corenet "github.com/xtls/xray-core/common/net"
	"github.com/xtls/xray-core/common/serial"
	"github.com/xtls/xray-core/common/session"
	core "github.com/xtls/xray-core/core"
	"github.com/xtls/xray-core/features/outbound"
	coreserial "github.com/xtls/xray-core/infra/conf/serial"
)

// MeasureOutboundDelayEx measures a real connection through the configured outbound.
// mode:
//   - "auto": TCP connect to addr first, TLS handshake if TCP fails, HTTP GET of url if both fail.
//   - "tcp": TCP connect to addr (host:port) through the outbound.
//   - "tls": TCP connect plus TLS handshake to addr, SNI = sni (default host from addr).
//   - "http" or anything else: full HTTP GET of url through the outbound.
//
// Probes go through the same outbound the app would use. "auto" reports the TCP-level round
// trip, mirroring how ryNet probes a server; a failed probe is retried once, and built core
// instances are reused for a few minutes so a ping series does not pay the core startup cost
// for every server.
func MeasureOutboundDelayEx(ConfigureFileContent string, mode string, addr string, sni string, url string, timeoutMs int64) (int64, error) {
	if timeoutMs <= 0 {
		timeoutMs = 5000
	}

	// Acquire (or reuse) the core before starting the probe timer: building a fresh core
	// takes seconds on a phone, and that time must not eat the probe budget.
	inst, release, err := acquireCore(ConfigureFileContent)
	if err != nil {
		return -1, err
	}
	defer release()

	// Every stage gets its own timeout budget so a slow TCP dial cannot consume the
	// time reserved for the TLS and HTTP fallbacks.
	stageCtx := func() (context.Context, context.CancelFunc) {
		return context.WithTimeout(context.Background(), time.Duration(timeoutMs)*time.Millisecond)
	}

	switch mode {
	case "auto":
		if addr != "" {
			// A zero delay means the transport acknowledged the dial locally without a
			// real round trip; fall through to the TLS handshake to get a real value.
			tcpCtx, tcpCancel := stageCtx()
			delay, dialErr := measureDialDelay(tcpCtx, inst, "tcp", addr, sni)
			tcpCancel()
			if delay > 0 {
				return delay, nil
			}
			tlsCtx, tlsCancel := stageCtx()
			delay, dialErr = measureDialDelay(tlsCtx, inst, "tls", addr, sni)
			tlsCancel()
			if delay > 0 {
				return delay, nil
			}
			_ = dialErr
		}
		httpCtx, httpCancel := stageCtx()
		defer httpCancel()
		return measureInstDelay(probeOutboundContext(httpCtx, inst), inst, url)
	case "tcp", "tls":
		dialCtx, dialCancel := stageCtx()
		defer dialCancel()
		return measureDialDelay(dialCtx, inst, mode, addr, sni)
	default:
		defaultCtx, defaultCancel := stageCtx()
		defer defaultCancel()
		return measureInstDelay(probeOutboundContext(defaultCtx, inst), inst, url)
	}
}

// MeasureConfigRoutingDelay measures an HTTP request through the config's own inbounds,
// so the request follows the config's routing rules and balancers instead of the
// default (first) outbound that core.Dial uses. It is used for full-JSON profiles such
// as «Автопилот», whose displayed ping must not depend on a single fallback location.
//
// Local inbound ports are replaced with free ports on 127.0.0.1; the built instance is
// cached by the rewritten config so later probes reuse a warm burst observatory.
func MeasureConfigRoutingDelay(ConfigureFileContent string, url string, timeoutMs int64) (int64, error) {
	if timeoutMs <= 0 {
		timeoutMs = 20000
	}
	rewritten, socksPort, err := rewriteInboundsForProbe(ConfigureFileContent)
	if err != nil {
		return -1, err
	}
	_, release, err := acquireRoutingCore(rewritten)
	if err != nil {
		return -1, err
	}
	defer release()

	proxyURL := neturl.URL{Scheme: "socks5", Host: fmt.Sprintf("127.0.0.1:%d", socksPort)}
	tr := &http.Transport{
		Proxy:               http.ProxyURL(&proxyURL),
		TLSHandshakeTimeout: 6 * time.Second,
	}
	defer tr.CloseIdleConnections()
	client := &http.Client{Transport: tr, Timeout: 6 * time.Second}

	deadline := time.Now().Add(time.Duration(timeoutMs) * time.Millisecond)
	var minDur int64 = -1
	var lastErr error
	for attempt := 0; attempt < 10 && time.Now().Before(deadline); attempt++ {
		req, reqErr := http.NewRequest("GET", url, nil)
		if reqErr != nil {
			return -1, reqErr
		}
		start := time.Now()
		resp, doErr := client.Do(req)
		if doErr == nil {
			_, _ = io.Copy(io.Discard, resp.Body)
			resp.Body.Close()
			if resp.StatusCode == http.StatusOK || resp.StatusCode == http.StatusNoContent {
				d := time.Since(start).Milliseconds()
				if minDur < 0 || d < minDur {
					minDur = d
				}
			} else {
				lastErr = fmt.Errorf("invalid status: %s", resp.Status)
			}
		} else {
			lastErr = doErr
		}
		if minDur >= 0 && attempt >= 2 {
			break
		}
		// The burst observatory needs a moment to probe the balancer members.
		time.Sleep(800 * time.Millisecond)
	}
	if minDur >= 0 {
		return minDur, nil
	}
	if lastErr == nil {
		lastErr = fmt.Errorf("no probe attempts left")
	}
	return -1, lastErr
}

// rewriteInboundsForProbe rebinds every local inbound to a free 127.0.0.1 port and
// returns the rewritten config plus the port of the socks inbound used for probing.
func rewriteInboundsForProbe(configJSON string) (string, int, error) {
	var root map[string]interface{}
	if err := json.Unmarshal([]byte(configJSON), &root); err != nil {
		return "", 0, fmt.Errorf("config parse error: %w", err)
	}
	used := map[int]bool{}
	freePort := func() int {
		for port := 20000; port < 20500; port++ {
			if used[port] {
				continue
			}
			l, lerr := net.Listen("tcp", fmt.Sprintf("127.0.0.1:%d", port))
			if lerr != nil {
				continue
			}
			l.Close()
			used[port] = true
			return port
		}
		return 0
	}
	socksPort := 0
	if raw, ok := root["inbounds"].([]interface{}); ok {
		for _, item := range raw {
			ib, ok := item.(map[string]interface{})
			if !ok {
				continue
			}
			port := freePort()
			if port == 0 {
				return "", 0, fmt.Errorf("no free local port for probe inbound")
			}
			ib["listen"] = "127.0.0.1"
			ib["port"] = port
			if proto, _ := ib["protocol"].(string); proto == "socks" && socksPort == 0 {
				socksPort = port
			}
		}
	}
	if socksPort == 0 {
		port := freePort()
		if port == 0 {
			return "", 0, fmt.Errorf("no free local port for probe inbound")
		}
		raw, _ := root["inbounds"].([]interface{})
		raw = append(raw, map[string]interface{}{
			"tag":      "ping-socks",
			"listen":   "127.0.0.1",
			"port":     port,
			"protocol": "socks",
			"settings": map[string]interface{}{"udp": false, "auth": "noauth"},
		})
		root["inbounds"] = raw
		socksPort = port
	}
	// Speed up the balancer warm-up on this probe-only core: the default 10s
	// sampling would leave leastLoad without health data for the first probes.
	if burst, ok := root["burstObservatory"].(map[string]interface{}); ok {
		if pingCfg, ok := burst["pingConfig"].(map[string]interface{}); ok {
			pingCfg["interval"] = "2s"
			pingCfg["sampling"] = 1
		}
	}
	out, err := json.Marshal(root)
	if err != nil {
		return "", 0, fmt.Errorf("config rebuild error: %w", err)
	}
	return string(out), socksPort, nil
}

var (
	routingCoreMu    sync.Mutex
	routingCoreCache = map[string]*coreCacheEntry{}
)

func acquireRoutingCore(configJSON string) (*core.Instance, func(), error) {
	startCoreJanitor()
	reapIdleCores()
	key := coreKey(configJSON)
	routingCoreMu.Lock()
	if entry, ok := routingCoreCache[key]; ok {
		entry.refs++
		entry.last = time.Now()
		routingCoreMu.Unlock()
		return entry.inst, func() { releaseRoutingCore(entry) }, nil
	}
	routingCoreMu.Unlock()

	inst, err := buildRoutingCoreBounded(configJSON)
	if err != nil {
		return nil, func() {}, err
	}

	routingCoreMu.Lock()
	if entry, ok := routingCoreCache[key]; ok {
		entry.refs++
		entry.last = time.Now()
		routingCoreMu.Unlock()
		inst.Close()
		return entry.inst, func() { releaseRoutingCore(entry) }, nil
	}
	entry := &coreCacheEntry{inst: inst, last: time.Now(), refs: 1}
	routingCoreCache[key] = entry
	routingCoreMu.Unlock()
	return inst, func() { releaseRoutingCore(entry) }, nil
}

func releaseRoutingCore(entry *coreCacheEntry) {
	routingCoreMu.Lock()
	entry.refs--
	entry.last = time.Now()
	routingCoreMu.Unlock()
}

func buildRoutingCoreBounded(configJSON string) (*core.Instance, error) {
	return buildWithQueueBound(configJSON, buildRoutingCore)
}

// buildRoutingCore keeps the inbounds and every app (router, observatory) so the
// probe follows the same routing and balancer selection as real traffic.
func buildRoutingCore(configJSON string) (*core.Instance, error) {
	config, err := coreserial.LoadJSONConfig(strings.NewReader(configJSON))
	if err != nil {
		return nil, fmt.Errorf("config load error: %w", err)
	}
	inst, err := core.New(config)
	if err != nil {
		return nil, fmt.Errorf("instance creation failed: %w", err)
	}
	if err := inst.Start(); err != nil {
		_ = inst.Close()
		return nil, fmt.Errorf("startup failed: %w", err)
	}
	return inst, nil
}

func measureDialDelay(ctx context.Context, inst *core.Instance, mode, addr, sni string) (int64, error) {
	if addr == "" {
		return -1, fmt.Errorf("empty probe address")
	}
	var lastErr error
	// One attempt on success; a failed probe is retried once.
	for attempt := 0; attempt < 2; attempt++ {
		select {
		case <-ctx.Done():
			return -1, ctx.Err()
		default:
		}
		delay, err := dialOnce(ctx, inst, mode, addr, sni)
		if err == nil {
			return delay, nil
		}
		lastErr = err
	}
	return -1, lastErr
}

func dialOnce(ctx context.Context, inst *core.Instance, mode, addr, sni string) (int64, error) {
	dest, err := corenet.ParseDestination("tcp:" + addr)
	if err != nil {
		return -1, err
	}
	start := time.Now()
	conn, err := core.Dial(probeOutboundContext(ctx, inst), inst, dest)
	if err != nil {
		return -1, err
	}
	defer conn.Close()
	if mode == "tls" {
		host := sni
		if host == "" {
			host = addr
			if h, _, splitErr := net.SplitHostPort(addr); splitErr == nil {
				host = h
			}
		}
		tlsConn := tls.Client(conn, &tls.Config{ServerName: host, InsecureSkipVerify: true})
		if err := tlsConn.HandshakeContext(ctx); err != nil {
			return -1, err
		}
	}
	return time.Since(start).Milliseconds(), nil
}

type coreCacheEntry struct {
	inst *core.Instance
	last time.Time
	refs int
}

var (
	coreCacheMu     sync.Mutex
	coreCache       = map[string]*coreCacheEntry{}
	coreJanitorOnce sync.Once
)

const (
	coreIdleTimeout   = 30 * time.Second
	coreJanitorPeriod = 10 * time.Second
)

func coreKey(configJSON string) string {
	sum := sha256.Sum256([]byte(configJSON))
	return hex.EncodeToString(sum[:])
}

// acquireCore returns a running core for the config, reusing a recently built instance.
// buildSem limits concurrent core builds: on a phone building too many xray instances
// at once can stall, leaving ping rows spinning forever.
var buildSem = make(chan struct{}, 3)

// buildDeadline bounds a single core build once it has a semaphore slot, so a stuck
// build cannot hang the caller.
const buildDeadline = 20 * time.Second

// buildQueueDeadline bounds waiting for a build slot. The build deadline starts only
// after the slot is acquired: otherwise the last locations of a large batch expire
// while they are still queued behind earlier builds.
const buildQueueDeadline = 90 * time.Second

func acquireCore(configJSON string) (*core.Instance, func(), error) {
	startCoreJanitor()
	key := coreKey(configJSON)

	coreCacheMu.Lock()
	if entry, ok := coreCache[key]; ok {
		entry.refs++
		entry.last = time.Now()
		coreCacheMu.Unlock()
		return entry.inst, func() { releaseCore(entry) }, nil
	}
	coreCacheMu.Unlock()

	inst, err := buildCoreBounded(configJSON)
	if err != nil {
		return nil, func() {}, err
	}

	coreCacheMu.Lock()
	if entry, ok := coreCache[key]; ok {
		entry.refs++
		entry.last = time.Now()
		coreCacheMu.Unlock()
		inst.Close()
		return entry.inst, func() { releaseCore(entry) }, nil
	}
	entry := &coreCacheEntry{inst: inst, last: time.Now(), refs: 1}
	coreCache[key] = entry
	coreCacheMu.Unlock()
	return inst, func() { releaseCore(entry) }, nil
}

func releaseCore(entry *coreCacheEntry) {
	coreCacheMu.Lock()
	entry.refs--
	entry.last = time.Now()
	coreCacheMu.Unlock()
}

func buildCoreBounded(configJSON string) (*core.Instance, error) {
	return buildWithQueueBound(configJSON, buildCore)
}

// buildWithQueueBound waits for a build slot under buildQueueDeadline, then gives
// the actual build its own buildDeadline budget.
func buildWithQueueBound(configJSON string, build func(string) (*core.Instance, error)) (*core.Instance, error) {
	queueCtx, cancelQueue := context.WithTimeout(context.Background(), buildQueueDeadline)
	defer cancelQueue()
	select {
	case buildSem <- struct{}{}:
	case <-queueCtx.Done():
		return nil, fmt.Errorf("core build queue timed out: %w", queueCtx.Err())
	}
	buildCtx, cancelBuild := context.WithTimeout(context.Background(), buildDeadline)
	defer cancelBuild()
	return runBuild(buildCtx, configJSON, build)
}

// buildProbeCore is the testable entry point: ctx covers both queue wait and build.
func buildProbeCore(ctx context.Context, configJSON string, build func(string) (*core.Instance, error)) (*core.Instance, error) {
	select {
	case buildSem <- struct{}{}:
	case <-ctx.Done():
		return nil, fmt.Errorf("core build queue timed out: %w", ctx.Err())
	}
	return runBuild(ctx, configJSON, build)
}

// The builder owns its semaphore slot until it actually exits. A caller timing out
// must neither allow more concurrent builders nor abandon a late running instance.
func runBuild(ctx context.Context, configJSON string, build func(string) (*core.Instance, error)) (*core.Instance, error) {
	type buildResult struct {
		inst *core.Instance
		err  error
	}
	done := make(chan buildResult)
	go func() {
		defer func() { <-buildSem }()
		inst, err := build(configJSON)
		select {
		case done <- buildResult{inst: inst, err: err}:
		case <-ctx.Done():
			if inst != nil {
				_ = inst.Close()
			}
		}
	}()
	select {
	case res := <-done:
		return res.inst, res.err
	case <-ctx.Done():
		return nil, fmt.Errorf("core build timed out: %w", ctx.Err())
	}
}

func buildCore(configJSON string) (*core.Instance, error) {
	config, err := coreserial.LoadJSONConfig(strings.NewReader(configJSON))
	if err != nil {
		return nil, fmt.Errorf("config load error: %w", err)
	}
	config.Inbound = nil
	if len(config.Outbound) > 0 && config.Outbound[0].Tag == "" {
		config.Outbound[0].Tag = "uralvpn-probe-default"
	}
	var essentialApp []*serial.TypedMessage
	for _, app := range config.App {
		if app.Type == "xray.app.proxyman.OutboundConfig" ||
			app.Type == "xray.app.dispatcher.Config" ||
			app.Type == "xray.app.log.Config" ||
			app.Type == "xray.app.policy.Config" ||
			app.Type == "xray.app.router.Config" ||
			strings.HasPrefix(app.Type, "xray.app.dns.") ||
			// Balancers in a routing config (e.g. «Автопилот») need their observatory
			// apps; without them core.New fails with "not all dependencies are resolved".
			strings.Contains(app.Type, "observatory") {
			essentialApp = append(essentialApp, app)
		}
	}
	config.App = essentialApp
	inst, err := core.New(config)
	if err != nil {
		return nil, fmt.Errorf("instance creation failed: %w", err)
	}
	if err := inst.Start(); err != nil {
		_ = inst.Close()
		return nil, fmt.Errorf("startup failed: %w", err)
	}
	return inst, nil
}

// Keep DNS routing intact while forcing the measured request through the tested
// outbound. Otherwise a direct/bypass rule for the test URL can report a dead VPN
// as healthy. DNS dispatches use their own instance context and normal routes.
func probeOutboundContext(ctx context.Context, inst *core.Instance) context.Context {
	manager, ok := inst.GetFeature(outbound.ManagerType()).(outbound.Manager)
	if ok {
		if handler := manager.GetDefaultHandler(); handler != nil && handler.Tag() != "" {
			return session.SetForcedOutboundTagToContext(ctx, handler.Tag())
		}
	}
	return ctx
}

func startCoreJanitor() {
	coreJanitorOnce.Do(func() {
		go func() {
			ticker := time.NewTicker(coreJanitorPeriod)
			defer ticker.Stop()
			for range ticker.C {
				reapIdleCores()
			}
		}()
	})
}

func reapIdleCores() {
	now := time.Now()
	closeIdleCores(now, &coreCacheMu, coreCache)
	closeIdleCores(now, &routingCoreMu, routingCoreCache)
}

func closeIdleCores(now time.Time, mu *sync.Mutex, cache map[string]*coreCacheEntry) {
	var expired []*core.Instance
	mu.Lock()
	for key, entry := range cache {
		if entry.refs == 0 && now.Sub(entry.last) > coreIdleTimeout {
			expired = append(expired, entry.inst)
			delete(cache, key)
		}
	}
	mu.Unlock()
	for _, inst := range expired {
		inst.Close()
	}
}

// MeasureOutboundDelayWarm measures a warm HTTP round-trip through the cached outbound core:
// the first request establishes the DNS/TCP/TLS/proxy connection, the second request reuses
// that connection and is the value returned when it succeeds. The first request keeps its own
// budget and is retried once (like the previous probe); if only the warm request fails, the
// successful first measurement is still reported, so a working location is never shown as
// unavailable because of a stale keep-alive connection or a slow cold start.
func MeasureOutboundDelayWarm(ConfigureFileContent string, url string) (int64, error) {
	return measureOutboundDelayWarm(ConfigureFileContent, url, 12*time.Second, 2, 6*time.Second)
}

// MeasureOutboundDelayWarmQuick is the short first pass of a batch ping. A dead
// location fails after one short attempt instead of holding a worker slot for the
// full 24 seconds; the regular full probe runs again in the retry pass.
func MeasureOutboundDelayWarmQuick(ConfigureFileContent string, url string, timeoutMs int64) (int64, error) {
	if timeoutMs <= 0 {
		timeoutMs = 6000
	}
	first := time.Duration(timeoutMs) * time.Millisecond
	warm := first / 2
	if warm < time.Second {
		warm = time.Second
	}
	return measureOutboundDelayWarm(ConfigureFileContent, url, first, 1, warm)
}

func measureOutboundDelayWarm(ConfigureFileContent string, url string, firstTimeout time.Duration, firstAttempts int, warmTimeout time.Duration) (int64, error) {
	if url == "" {
		url = "https://www.gstatic.com/generate_204"
	}
    minimumBody := int64(0)
    if strings.HasSuffix(url, "#uralvpn-body=32768") {
        minimumBody = 32768
        url = strings.TrimSuffix(url, "#uralvpn-body=32768")
    }
	inst, release, err := acquireCore(ConfigureFileContent)
	if err != nil {
		return -1, err
	}
	defer release()

	tr := &http.Transport{
		TLSHandshakeTimeout: 6 * time.Second,
		DisableKeepAlives:   false,
		MaxIdleConnsPerHost: 1,
		DialContext: func(ctx context.Context, network, addr string) (net.Conn, error) {
			dest, err := corenet.ParseDestination(fmt.Sprintf("%s:%s", network, addr))
			if err != nil {
				return nil, err
			}
			return core.Dial(probeOutboundContext(ctx, inst), inst, dest)
		},
	}
	defer tr.CloseIdleConnections()
	client := &http.Client{Transport: tr}

	request := func(timeout time.Duration) (int64, error) {
		ctx, cancel := context.WithTimeout(context.Background(), timeout)
		defer cancel()
		req, err := http.NewRequestWithContext(ctx, "GET", url, nil)
		if err != nil {
			return -1, err
		}
		start := time.Now()
		resp, err := client.Do(req)
		if err != nil {
			return -1, err
		}
        readErr := readProbeBody(resp.Body, minimumBody)
        _ = resp.Body.Close()
        if readErr != nil { return -1, readErr }
		if resp.StatusCode != http.StatusOK && resp.StatusCode != http.StatusNoContent {
			return -1, fmt.Errorf("invalid status: %s", resp.Status)
		}
		delay := time.Since(start).Milliseconds()
		if delay < 1 {
			delay = 1
		}
		return delay, nil
	}

	// The full probe uses two attempts with independent 12s budgets, as in the
	// pre-warm probe: a cold tunnel through a mobile network must not consume the
	// budget of the warm measurement. The quick first pass uses one short attempt.
	var first int64
	var lastErr error
	for attempt := 0; attempt < firstAttempts && first <= 0; attempt++ {
		delay, reqErr := request(firstTimeout)
		if reqErr == nil && delay > 0 {
			first = delay
			break
		}
		lastErr = reqErr
	}
	if first <= 0 {
		return -1, lastErr
	}
	// Second request goes over the open connection; when it fails, keep the first result.
	if warm, warmErr := request(warmTimeout); warmErr == nil && warm > 0 {
		return warm, nil
	}
	return first, nil
}

// A transfer check succeeds only after the requested body bytes arrive.
func readProbeBody(body io.Reader, minimum int64) error {
    if minimum > 0 {
        _, err := io.CopyN(io.Discard, body, minimum)
        return err
    }
    _, err := io.Copy(io.Discard, io.LimitReader(body, 65536))
    return err
}
