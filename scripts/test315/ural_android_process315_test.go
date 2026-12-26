package router

import (
	"testing"

	"github.com/xtls/xray-core/common/net"
	"github.com/xtls/xray-core/common/session"
	"github.com/xtls/xray-core/features/routing"
	"github.com/xtls/xray-core/features/routing/dns"
	routingsession "github.com/xtls/xray-core/features/routing/session"
)

func TestUralAndroidOriginalDestination(t *testing.T) {
	for _, item := range []struct {
		name, ip string
		udp bool
	}{
		{"FakeDNSIPv4TCP", "198.18.0.37", false},
		{"SniffedRealIPv4TCP", "203.0.113.37", false},
		{"FakeDNSIPv6TCP", "fc00::37", false},
		{"FakeDNSIPv4UDP", "198.18.0.37", true},
		{"FakeDNSIPv6UDP", "fc00::37", true},
	} {
		t.Run(item.name, func(t *testing.T) {
			destination := net.TCPDestination(net.ParseAddress(item.ip), 443)
			target := net.TCPDestination(net.DomainAddress("fixture.example"), 8443)
			if item.udp { destination.Network = net.Network_UDP; target.Network = net.Network_UDP }
			base := &routingsession.Context{Outbound: &session.Outbound{
				OriginalTarget: destination, Target: target,
			}}
			// A nil DNS client would panic if the helper tried to resolve Target.
			var ctx routing.Context = base
			for depth := 0; depth < 3; depth++ {
				ip, port := uralAndroidProcessDestination(ctx)
				if ip != item.ip || port != 443 { t.Fatalf("got %s:%d, wanted original %s:443", ip, port, item.ip) }
				ctx = &dns.ResolvableContext{Context: ctx}
			}
			if base.Outbound.Target.Address.Domain() != "fixture.example" { t.Fatal("routing destination mutated") }
		})
	}
}

func TestUralAndroidMissingOriginalKeepsFallback(t *testing.T) {
	for _, ctx := range []routing.Context{
		&routingsession.Context{},
		&routingsession.Context{Outbound:&session.Outbound{Target:net.TCPDestination(net.ParseAddress("203.0.113.8"),443)}},
		&routingsession.Context{Outbound:&session.Outbound{OriginalTarget:net.TCPDestination(net.DomainAddress("fixture.example"),443)}},
	} {
		ip, port := uralAndroidProcessDestination(ctx)
		if ip != "" || port != 0 { t.Fatalf("invented socket identity %s:%d", ip,port) }
	}
}
