package router

import (
	"github.com/xtls/xray-core/features/routing"
	"github.com/xtls/xray-core/features/routing/dns"
	routingsession "github.com/xtls/xray-core/features/routing/session"
)

// Android identifies a socket by the address the application actually dialed.
// FakeDNS must replace Target with a domain even with routeOnly enabled. Reading
// Target or resolving that domain then looks up a different socket and loses UID.
// Keep this helper separate from the DNS fallback: it must never perform a lookup.
func uralAndroidProcessDestination(ctx routing.Context) (string, uint16) {
	for {
		wrapped, ok := ctx.(*dns.ResolvableContext)
		if !ok {
			break
		}
		ctx = wrapped.Context
	}
	if original, ok := ctx.(*routingsession.Context); ok && original.Outbound != nil {
		target := original.Outbound.OriginalTarget
		if target.IsValid() && target.Address.Family().IsIP() {
			return target.Address.IP().String(), uint16(target.Port)
		}
	}
	return "", 0
}
