#!/usr/bin/env python3
"""Integrate the opt-in profile resolver for direct HTTP and HTTPS."""
import sys
from pathlib import Path

core, app = map(Path, sys.argv[1:])

def edit(path, replacements):
    data = path.read_text()
    for old, new in replacements:
        if data.count(old) != 1:
            raise SystemExit(f"unexpected anchor count in {path.name}: {old[:80]!r}")
        data = data.replace(old, new)
    path.write_text(data)

d = core / "common" / "uraldirectdns"
d.mkdir()
(d / "policy.go").write_text(r'''package uraldirectdns

import (
    "context"
    stdnet "net"
    "strings"
    "sync/atomic"

    "github.com/xtls/xray-core/common/net"
)

type routeKey struct{}
type dnsPolicy struct { upstreams map[string]bool }
var directDNS atomic.Pointer[dnsPolicy]

func SetProfileDNS(enabled bool, upstreams string) {
    if !enabled {
        directDNS.Store(nil)
        return
    }
    policy := &dnsPolicy{upstreams: make(map[string]bool)}
    for _, host := range strings.Split(upstreams, ",") {
        if host != "" { policy.upstreams[normalizedHost(host)] = true }
    }
    directDNS.Store(policy)
}

func WithOutbound(ctx context.Context, tag string) context.Context {
    if directDNS.Load() == nil { return ctx }
    return context.WithValue(ctx, routeKey{}, tag == "direct")
}

func normalizedHost(host string) string {
    return strings.ToLower(strings.TrimSuffix(host, "."))
}

func publicName(host string) bool {
    name := normalizedHost(host)
    if !strings.Contains(name, ".") || strings.ContainsAny(name, " /:@") || stdnet.ParseIP(name) != nil {
        return false
    }
    for _, suffix := range []string{".local", ".localhost", ".localdomain", ".lan", ".home", ".home.arpa", ".internal", ".corp", ".intranet", ".arpa", ".onion", ".test", ".invalid", ".example"} {
        if strings.HasSuffix(name, suffix) { return false }
    }
    return true
}

func ProfileMode(ctx context.Context, dest net.Destination) bool {
    policy := directDNS.Load()
    direct, _ := ctx.Value(routeKey{}).(bool)
    if policy == nil || !direct || dest.Network != net.Network_TCP ||
        (dest.Port != 80 && dest.Port != 443) || !dest.Address.Family().IsDomain() {
        return false
    }
    host := normalizedHost(dest.Address.Domain())
    return publicName(host) && !policy.upstreams[host]
}

func PublicAnswer(ip net.IP) bool {
    if !ip.IsGlobalUnicast() || ip.IsPrivate() { return false }
    if v4 := ip.To4(); v4 != nil {
        if v4[0] == 198 && (v4[1] == 18 || v4[1] == 19) { return false }
        if v4[0] == 100 && (v4[1] & 0xc0) == 64 { return false }
        if v4[0] == 0 { return false }
    }
    return true
}

''')
(d / "policy_test.go").write_text(r'''package uraldirectdns

import (
    "context"
    stdnet "net"
    "testing"
    "github.com/xtls/xray-core/common/net"
)

func TestProfilePolicy(t *testing.T) {
    defer SetProfileDNS(false, "")
    web := net.TCPDestination(net.DomainAddress("example.net"), 443)
    if ProfileMode(WithOutbound(context.Background(), "direct"), web) { t.Fatal("default changed") }
    SetProfileDNS(true, "doh.example.net")
    direct := WithOutbound(context.Background(), "direct")
    if !ProfileMode(direct, web) ||
        !ProfileMode(direct, net.TCPDestination(net.DomainAddress("other.example.net"),80)) {
        t.Fatal("direct web policy not selected")
    }
    if ProfileMode(WithOutbound(direct, "proxy"), web) ||
        ProfileMode(direct, net.UDPDestination(net.DomainAddress("example.net"),443)) ||
        ProfileMode(direct, net.TCPDestination(net.DomainAddress("printer.local"),443)) ||
        ProfileMode(direct, net.TCPDestination(net.DomainAddress("router"),443)) ||
        ProfileMode(direct, net.TCPDestination(net.DomainAddress("DOH.EXAMPLE.NET."),443)) {
        t.Fatal("excluded traffic modified")
    }
    for _, ip := range []string{"198.19.1.1","100.64.1.1","192.168.1.1","127.0.0.1","fc00::1","0.1.2.3",""} {
        if PublicAnswer(stdnet.ParseIP(ip)) { t.Fatal("non-public answer accepted") }
    }
    if !PublicAnswer(stdnet.ParseIP("1.1.1.1")) || !PublicAnswer(stdnet.ParseIP("2606:4700:4700::1111")) {
        t.Fatal("public answer rejected")
    }
}
''')

imp = '\t"github.com/xtls/xray-core/common/session"\n'
edit(core / "app/dispatcher/default.go", [
    (imp, imp+'\t"github.com/xtls/xray-core/common/uraldirectdns"\n'),
    ('\thandler.Dispatch(ctx, link)\n',
     '\thandler.Dispatch(uraldirectdns.WithOutbound(ctx, handler.Tag()), link)\n'),
])
edit(core / "proxy/freedom/freedom.go", [
    (imp, imp+'\t"github.com/xtls/xray-core/common/uraldirectdns"\n'),
    ('\tvar blockedRule *Firewall\n\terr := retry.ExponentialBackoff(5, 100).On(func() error {',
     '''\tvar blockedRule *Firewall
\tprofile := uraldirectdns.ProfileMode(ctx, destination) && defaultRule == nil && len(h.firewall) == 0 && !h.usesDialerProxy && h.config.DestinationOverride == nil
\terr := retry.ExponentialBackoff(5, 100).On(func() error {'''),
    ('\t\tvar rawConn stat.Connection\n\t\tvar err error\n\t\tif destination.Network == net.Network_UDP {\n',
     '''\t\tif profile {
\t\t\tprofile = false
\t\t\tips, lookupErr := internet.LookupForIP(ctx, destination.Address.Domain(), internet.DomainStrategy_USE_IP, outGateway)
\t\t\tif lookupErr == nil {
\t\t\t\tfor _, ip := range ips {
\t\t\t\t\tif !uraldirectdns.PublicAnswer(ip) { continue }
\t\t\t\t\tresolved := destination
\t\t\t\t\tresolved.Address = net.IPAddress(ip)
\t\t\t\t\tvar pconn stat.Connection
\t\t\t\t\tvar perr error
\t\t\t\t\tif resolved.Network == net.Network_UDP {
\t\t\t\t\t\tpconn, perr = h.parent.StreamSettings.FinalMask.DialUDP(ctx, resolved)
\t\t\t\t\t} else {
\t\t\t\t\t\tpconn, perr = h.parent.Transport.Dial(ctx, resolved)
\t\t\t\t\t}
\t\t\t\t\tif perr == nil {
\t\t\t\t\t\tconn = h.parent.WrapStatConn(pconn)
\t\t\t\t\t\treturn nil
\t\t\t\t\t}
\t\t\t\t\tbreak
\t\t\t\t}
\t\t\t}
\t\t}
\t\tvar rawConn stat.Connection
\t\tvar err error
\t\tif destination.Network == net.Network_UDP {
'''),
])

binding = app.parent / "AndroidLibXrayLite" / "ural_dns_experiment.go"
binding.write_text("""package libv2ray

import "github.com/xtls/xray-core/common/uraldirectdns"

func SetUralProfileDns(enabled bool, upstreams string) { uraldirectdns.SetProfileDNS(enabled, upstreams) }
""")

app_sources = app / "app/src/main/java/com/v2ray/ang"
edit(app_sources / "core/CoreServiceManager.kt", [
    ('import libv2ray.ProcessFinder\n', 'import libv2ray.ProcessFinder\nimport libv2ray.Libv2ray\nimport com.v2ray.ang.handler.UralDirectDns\n'),
    ('        coreController.startLoop(result.content, tunFd)\n', '''        val dnsUpstreams = if (MmkvManager.decodeSettingsBool(UralDirectDns.KEY, true)) {
            UralDirectDns.upstreams(result.content)
        } else {
            null
        }
        Libv2ray.setUralProfileDns(dnsUpstreams != null, dnsUpstreams.orEmpty())
        coreController.startLoop(result.content, tunFd)
'''),
])
(app_sources / "handler/UralDirectDns.kt").write_text(r'''package com.v2ray.ang.handler

import com.google.gson.JsonParser
import java.net.URI
import java.util.Locale

object UralDirectDns {
    const val KEY = "ural_direct_profile_dns"

    // null: absent, malformed or no real upstream. An empty string permits literal-IP upstreams.
    fun upstreams(json: String): String? = runCatching {
        val servers = JsonParser.parseString(json).asJsonObject.getAsJsonObject("dns")
            ?.getAsJsonArray("servers") ?: return null
        val names = mutableSetOf<String>()
        var hasRemote = false
        for (entry in servers) {
            val address = when {
                entry.isJsonPrimitive && entry.asJsonPrimitive.isString -> entry.asString
                entry.isJsonObject -> entry.asJsonObject.get("address")
                    ?.takeIf { it.isJsonPrimitive && it.asJsonPrimitive.isString }?.asString
                else -> null
            }?.trim()?.lowercase(Locale.ROOT) ?: continue
            if (address.isEmpty() || address in setOf("localhost", "fakedns", "fakedns+others")) continue
            val host = if (address.contains("://")) URI(address).host else {
                if (address.count { it == ':' } == 1) address.substringBefore(':') else address
            }
            if (host.isNullOrBlank() || host == "localhost" || host == "local") continue
            hasRemote = true
            if (host.contains('.') && !host.all { it.isDigit() || it == '.' }) names.add(host.trimEnd('.'))
        }
        if (hasRemote) names.joinToString(",") else null
    }.getOrNull()
}
''')
test_sources = app / "app/src/test/java/com/v2ray/ang/handler"
(test_sources / "UralDirectDnsTest.kt").write_text(r'''package com.v2ray.ang.handler

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Test

class UralDirectDnsTest {
    @Test fun ignoresMissingOrVirtualUpstream() {
        assertNull(UralDirectDns.upstreams("{}"))
        assertNull(UralDirectDns.upstreams("""{"dns":{"servers":["fakedns","localhost"]}}"""))
    }

    @Test fun excludesDohHostFromExperiment() {
        assertEquals("resolver.example.net", UralDirectDns.upstreams(
            """{"dns":{"servers":["fakedns","1.1.1.1",{"address":"https://resolver.example.net/dns-query"}]}}"""
        ))
        assertEquals("", UralDirectDns.upstreams("""{"dns":{"servers":["1.1.1.1"]}}"""))
    }
}
''')

routing = app_sources / "ui/routing"
edit(routing / "UralRoutingActivity.kt", [
    ('            onFakeDnsChange = viewModel::setFakeDnsEnabled,\n', '            onFakeDnsChange = viewModel::setFakeDnsEnabled,\n            onDirectProfileDnsChange = viewModel::setDirectProfileDns,\n'),
    ('    onSubscriptionDnsClick: () -> Unit = {},\n', '    onSubscriptionDnsClick: () -> Unit = {},\n    onDirectProfileDnsChange: (Boolean) -> Unit = {},\n'),
    ('            SettingsSwitchItem(\n                title = stringResource(R.string.title_ural_fakedns),', '''            SettingsSwitchItem(
                title = stringResource(R.string.routing_direct_dns_mode),
                summary = stringResource(
                    if (uiState.directProfileDns) R.string.routing_direct_dns_profile
                    else R.string.routing_direct_dns_system
                ),
                checked = uiState.directProfileDns,
                onCheckedChange = onDirectProfileDnsChange
            )
            SettingsSwitchItem(
                title = stringResource(R.string.title_ural_fakedns),'''),
])
edit(routing / "UralRoutingViewModel.kt", [
    ('import com.v2ray.ang.handler.MmkvManager\n', 'import com.v2ray.ang.handler.MmkvManager\nimport com.v2ray.ang.handler.UralDirectDns\n'),
    ('    val fakeDnsEnabled: Boolean = true,\n', '    val fakeDnsEnabled: Boolean = true,\n    val directProfileDns: Boolean = false,\n'),
    ('            fakeDnsEnabled = MmkvManager.decodeSettingsBool(AppConfig.PREF_URALVPN_FAKE_DNS_ENABLED, true),\n',
     '            fakeDnsEnabled = MmkvManager.decodeSettingsBool(AppConfig.PREF_URALVPN_FAKE_DNS_ENABLED, true),\n            directProfileDns = MmkvManager.decodeSettingsBool(UralDirectDns.KEY, true),\n'),
    ('    fun setFakeDnsEnabled(value: Boolean) {\n', '''    fun setDirectProfileDns(value: Boolean) {
        _uiState.value = _uiState.value.copy(directProfileDns = value)
    }

    fun setFakeDnsEnabled(value: Boolean) {
'''),
    ('        if (state.directDomains == previousDirect && state.proxyDomains == previousProxy &&\n            state.fakeDnsEnabled == previousFakeDns\n',
     '        val previousProfileDns = MmkvManager.decodeSettingsBool(UralDirectDns.KEY, true)\n        if (state.directDomains == previousDirect && state.proxyDomains == previousProxy &&\n            state.fakeDnsEnabled == previousFakeDns && state.directProfileDns == previousProfileDns\n'),
    ('        if (!directSaved || !proxySaved || !fakeDnsSaved) {\n', '''        val profileSaved = runCatching {
            MmkvManager.encodeSettings(UralDirectDns.KEY, state.directProfileDns)
        }.getOrDefault(false)
        if (!directSaved || !proxySaved || !fakeDnsSaved || !profileSaved) {
            runCatching { MmkvManager.encodeSettings(UralDirectDns.KEY, previousProfileDns) }
'''),
])
resources = app / "app/src/main/res"
for locale, strings_xml in [
    ("values", """    <string name="routing_direct_dns_mode">DNS for direct web connections</string>
    <string name="routing_direct_dns_system">System DNS</string>
    <string name="routing_direct_dns_profile">Profile DNS · system DNS as fallback</string>
"""),
    ("values-ru", """    <string name="routing_direct_dns_mode">DNS для прямых подключений к сайтам</string>
    <string name="routing_direct_dns_system">Системный DNS</string>
    <string name="routing_direct_dns_profile">DNS профиля · системный DNS как резерв</string>
"""),
]:
    edit(resources / locale / "strings.xml", [("</resources>", strings_xml + "</resources>")])

