#!/usr/bin/env python3
"""Bind dialer DNS and dialerProxy to the Xray instance carried by its context (Xray 26.12+)."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def replace_once(text, old, new, what):
    if text.count(old) != 1:
        raise SystemExit(f"instance-dns: anchor {what} count={text.count(old)}")
    return text.replace(old, new, 1)


path = root / "transport/internet/dialer.go"
text = path.read_text()
text = replace_once(text, '\t"strings"\n\t"sync/atomic"\n', '\t"strings"\n\t"sync"\n\t"sync/atomic"\n', "sync import")
old_var = '''var (
	dnsClient dns.Client
	obm       outbound.Manager
)
'''
new_var = '''var (
	systemClientsMu sync.RWMutex
	dnsClient       dns.Client
	obm             outbound.Manager
)

type systemClientsKey struct{}
type systemClientsGetter func() (dns.Client, outbound.Manager)

func ContextWithSystemClients(ctx context.Context, get func() (dns.Client, outbound.Manager)) context.Context {
	return context.WithValue(ctx, systemClientsKey{}, systemClientsGetter(get))
}

func clientsForContext(ctx context.Context) (dns.Client, outbound.Manager) {
	if get, ok := ctx.Value(systemClientsKey{}).(systemClientsGetter); ok {
		return get()
	}
	systemClientsMu.RLock()
	defer systemClientsMu.RUnlock()
	return dnsClient, obm
}
'''
text = replace_once(text, old_var, new_var, "var block")
text = replace_once(
    text,
    'func LookupForIP(ctx context.Context, domain string, strategy DomainStrategy, localAddr net.Address) ([]net.IP, error) {\n\tif dnsClient == nil {',
    'func LookupForIP(ctx context.Context, domain string, strategy DomainStrategy, localAddr net.Address) ([]net.IP, error) {\n\tclient, _ := clientsForContext(ctx)\n\tif client == nil {',
    "LookupForIP",
)
text = text.replace('dnsClient.LookupIP(', 'client.LookupIP(')
text = replace_once(
    text,
    'func DialSystem(ctx context.Context, dest net.Destination, sockopt *SocketConfig) (net.Conn, error) {\n',
    'func DialSystem(ctx context.Context, dest net.Destination, sockopt *SocketConfig) (net.Conn, error) {\n\t_, obm := clientsForContext(ctx)\n',
    "DialSystem",
)
text = replace_once(
    text,
    'func InitSystemDialer(dc dns.Client, om outbound.Manager) {\n\tdnsClient = dc\n\tobm = om\n}',
    'func InitSystemDialer(dc dns.Client, om outbound.Manager) {\n\tsystemClientsMu.Lock()\n\tdefer systemClientsMu.Unlock()\n\tdnsClient = dc\n\tobm = om\n}',
    "InitSystemDialer",
)
path.write_text(text)

path = root / "core/runtime/instance.go"
text = path.read_text()
text = replace_once(
    text,
    '\t"github.com/xtls/xray-core/core/configpb"\n',
    '\t"github.com/xtls/xray-core/core/configpb"\n\tappoutbound "github.com/xtls/xray-core/app/outbound"\n\t"github.com/xtls/xray-core/transport/internet"\n',
    "runtime imports",
)
old_ctx = '''func ContextWithInstance(ctx context.Context, instance *Instance) context.Context {
	if FromContext(ctx) == instance {
		return ctx
	}
	return context.WithValue(ctx, instanceKey{}, instance)
}
'''
new_ctx = '''func ContextWithInstance(ctx context.Context, instance *Instance) context.Context {
	if FromContext(ctx) == instance {
		return ctx
	}
	ctx = context.WithValue(ctx, instanceKey{}, instance)
	if instance != nil {
		ctx = internet.ContextWithSystemClients(ctx, func() (dnstypes.Client, appoutbound.Manager) {
			return instance.DNS, instance.Outbound
		})
	}
	return ctx
}
'''
text = replace_once(text, old_ctx, new_ctx, "ContextWithInstance")
path.write_text(text)
print("INSTANCE_DNS_ISOLATION_APPLIED")
