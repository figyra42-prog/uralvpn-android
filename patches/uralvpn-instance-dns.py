#!/usr/bin/env python3
"""Bind dialer DNS and dialerProxy to the Xray instance carried by its context.

Applied after uralvpn-direct-dns.py to the pinned 676eaf66f8f0 source tree.
The legacy context-free API remains available for upstream callers.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise SystemExit("Pinned Xray source changed; refusing an ambiguous DNS patch")
    return text.replace(old, new, 1)


path = root / "transport/internet/dialer.go"
text = path.read_text()
text = replace_once(text, '\t"strings"\n', '\t"strings"\n\t"sync"\n')
text = replace_once(text, 'var (\n\tdnsClient dns.Client', 'var (\n\tsystemClientsMu sync.RWMutex\n\tdnsClient dns.Client')
old = 'func LookupForIP(domain string, strategy DomainStrategy, localAddr net.Address) ([]net.IP, error) {\n\tif dnsClient == nil {'
new = '''type systemClientsKey struct{}
type systemClientsGetter func() (dns.Client, outbound.Manager)

// ContextWithSystemClients keeps temporary probe instances from replacing the
// resolver and dialerProxy manager used by an already running VPN instance.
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

func LookupForIP(domain string, strategy DomainStrategy, localAddr net.Address) ([]net.IP, error) {
	return LookupForIPContext(context.Background(), domain, strategy, localAddr)
}

func LookupForIPContext(ctx context.Context, domain string, strategy DomainStrategy, localAddr net.Address) ([]net.IP, error) {
	client, _ := clientsForContext(ctx)
	if client == nil {'''
text = replace_once(text, old, new)
text = text.replace('dnsClient.LookupIP(', 'client.LookupIP(')
text = replace_once(text, 'func DialSystem(ctx context.Context, dest net.Destination, sockopt *SocketConfig) (net.Conn, error) {',
    'func DialSystem(ctx context.Context, dest net.Destination, sockopt *SocketConfig) (net.Conn, error) {\n\t_, obm := clientsForContext(ctx)')
text = replace_once(text, 'ips, err := LookupForIP(dest.Address.Domain(), finalStrategy, src)',
    'ips, err := LookupForIPContext(ctx, dest.Address.Domain(), finalStrategy, src)')
text = replace_once(text, 'func InitSystemDialer(dc dns.Client, om outbound.Manager) {',
    'func InitSystemDialer(dc dns.Client, om outbound.Manager) {\n\tsystemClientsMu.Lock()\n\tdefer systemClientsMu.Unlock()')
path.write_text(text)

path = root / "core/context.go"
text = path.read_text()
text = replace_once(text, '\t"context"\n', '''\t"context"
	"github.com/xtls/xray-core/features/dns"
	"github.com/xtls/xray-core/features/outbound"
	"github.com/xtls/xray-core/transport/internet"
''')
text = replace_once(text, '\t\tctx = context.WithValue(ctx, xrayKey, v)\n\t}\n\treturn ctx', '''		ctx = context.WithValue(ctx, xrayKey, v)
	}
	if v != nil {
		ctx = internet.ContextWithSystemClients(ctx, func() (dns.Client, outbound.Manager) {
			client, _ := v.GetFeature(dns.ClientType()).(dns.Client)
			manager, _ := v.GetFeature(outbound.ManagerType()).(outbound.Manager)
			return client, manager
		})
	}
	return ctx''')
path.write_text(text)

path = root / "app/proxyman/outbound/handler.go"
text = path.read_text()
text = replace_once(text, 'internet.LookupForIP(ob.Target.Address.Domain(), strategy, nil)',
    'internet.LookupForIPContext(ctx, ob.Target.Address.Domain(), strategy, nil)')
path.write_text(text)

path = root / "proxy/freedom/freedom.go"
text = path.read_text()
text = replace_once(text, 'h := new(Handler)', 'h := &Handler{dnsContext: ctx}')
text = replace_once(text, 'type Handler struct {', 'type Handler struct {\n\tdnsContext context.Context')
# Direct-DNS policy adds another lookup in Process; every Process lookup has ctx.
text = replace_once(text, 'internet.LookupForIP(b.UDP.Address.Domain(), strategy, w.OutGateway)',
    'internet.LookupForIPContext(w.dnsContext, b.UDP.Address.Domain(), strategy, w.OutGateway)')
text = text.replace('internet.LookupForIP(', 'internet.LookupForIPContext(ctx, ')
path.write_text(text)
print("INSTANCE_DNS_ISOLATION_APPLIED")
