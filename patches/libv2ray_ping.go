package libv2ray

import (
	"context"
	"crypto/tls"
	"fmt"
	"net"
	"strings"
	"time"

	corenet "github.com/xtls/xray-core/common/net"
	"github.com/xtls/xray-core/common/serial"
	core "github.com/xtls/xray-core/core"
	coreserial "github.com/xtls/xray-core/infra/conf/serial"
)

// MeasureOutboundDelayEx measures a real connection through the configured outbound.
// mode:
//   - "tcp": TCP connect to addr (host:port) through the outbound.
//   - "tls": TCP connect plus TLS handshake to addr, SNI = sni (default host from addr).
//   - "http" or anything else: full HTTP GET of url through the outbound.
//
// The measurement goes through the same outbound the app would use, mirroring how ryNet
// probes a server: the test target is reached through the tunnel, the best of two attempts
// is returned in milliseconds.
func MeasureOutboundDelayEx(ConfigureFileContent string, mode string, addr string, sni string, url string, timeoutMs int64) (int64, error) {
	if timeoutMs <= 0 {
		timeoutMs = 8000
	}
	ctx, cancel := context.WithTimeout(context.Background(), time.Duration(timeoutMs)*time.Millisecond)
	defer cancel()

	config, err := coreserial.LoadJSONConfig(strings.NewReader(ConfigureFileContent))
	if err != nil {
		return -1, fmt.Errorf("config load error: %w", err)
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
		return -1, fmt.Errorf("instance creation failed: %w", err)
	}
	if err := inst.Start(); err != nil {
		return -1, fmt.Errorf("startup failed: %w", err)
	}
	defer inst.Close()

	switch mode {
	case "tcp", "tls":
		return measureDialDelay(ctx, inst, mode, addr, sni)
	default:
		return measureInstDelay(ctx, inst, url)
	}
}

func measureDialDelay(ctx context.Context, inst *core.Instance, mode, addr, sni string) (int64, error) {
	if addr == "" {
		return -1, fmt.Errorf("empty probe address")
	}
	var best int64 = -1
	var lastErr error
	const attempts = 2
	for i := 0; i < attempts; i++ {
		select {
		case <-ctx.Done():
			if best >= 0 {
				return best, nil
			}
			return -1, ctx.Err()
		default:
		}
		dest, err := corenet.ParseDestination("tcp:" + addr)
		if err != nil {
			lastErr = err
			continue
		}
		start := time.Now()
		conn, err := core.Dial(ctx, inst, dest)
		if err != nil {
			lastErr = err
			continue
		}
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
				conn.Close()
				lastErr = err
				continue
			}
			conn = tlsConn
		}
		duration := time.Since(start).Milliseconds()
		conn.Close()
		if best < 0 || duration < best {
			best = duration
		}
	}
	if best < 0 {
		return -1, lastErr
	}
	return best, nil
}
