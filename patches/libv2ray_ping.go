package libv2ray

import (
	"context"
	"crypto/sha256"
	"crypto/tls"
	"encoding/hex"
	"fmt"
	"net"
	"strings"
	"sync"
	"time"

	corenet "github.com/xtls/xray-core/common/net"
	"github.com/xtls/xray-core/common/serial"
	core "github.com/xtls/xray-core/core"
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
		return measureInstDelay(httpCtx, inst, url)
	case "tcp", "tls":
		dialCtx, dialCancel := stageCtx()
		defer dialCancel()
		return measureDialDelay(dialCtx, inst, mode, addr, sni)
	default:
		defaultCtx, defaultCancel := stageCtx()
		defer defaultCancel()
		return measureInstDelay(defaultCtx, inst, url)
	}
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
	conn, err := core.Dial(ctx, inst, dest)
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
	coreIdleTimeout   = 2 * time.Minute
	coreJanitorPeriod = 30 * time.Second
)

func coreKey(configJSON string) string {
	sum := sha256.Sum256([]byte(configJSON))
	return hex.EncodeToString(sum[:])
}

// acquireCore returns a running core for the config, reusing a recently built instance.
// buildSem limits concurrent core builds: on a phone building more than a couple of
// xray instances at once can stall, leaving ping rows spinning forever.
var buildSem = make(chan struct{}, 2)

// buildDeadline bounds a single core build so a stuck build cannot hang the caller.
const buildDeadline = 12 * time.Second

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
	buildSem <- struct{}{}
	defer func() { <-buildSem }()

	type buildResult struct {
		inst *core.Instance
		err  error
	}
	done := make(chan buildResult, 1)
	go func() {
		inst, err := buildCore(configJSON)
		done <- buildResult{inst: inst, err: err}
	}()
	select {
	case res := <-done:
		return res.inst, res.err
	case <-time.After(buildDeadline):
		return nil, fmt.Errorf("core build timed out")
	}
}

func buildCore(configJSON string) (*core.Instance, error) {
	config, err := coreserial.LoadJSONConfig(strings.NewReader(configJSON))
	if err != nil {
		return nil, fmt.Errorf("config load error: %w", err)
	}
	config.Inbound = nil
	var essentialApp []*serial.TypedMessage
	for _, app := range config.App {
		if app.Type == "xray.app.proxyman.OutboundConfig" ||
			app.Type == "xray.app.dispatcher.Config" ||
			app.Type == "xray.app.log.Config" {
			essentialApp = append(essentialApp, app)
		}
	}
	config.App = essentialApp
	inst, err := core.New(config)
	if err != nil {
		return nil, fmt.Errorf("instance creation failed: %w", err)
	}
	if err := inst.Start(); err != nil {
		return nil, fmt.Errorf("startup failed: %w", err)
	}
	return inst, nil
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
	var expired []*core.Instance
	coreCacheMu.Lock()
	for key, entry := range coreCache {
		if entry.refs == 0 && now.Sub(entry.last) > coreIdleTimeout {
			expired = append(expired, entry.inst)
			delete(coreCache, key)
		}
	}
	coreCacheMu.Unlock()
	for _, inst := range expired {
		inst.Close()
	}
}
