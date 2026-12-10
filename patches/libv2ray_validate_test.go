package libv2ray

import (
	"fmt"
	"strings"
	"testing"
)

func TestValidateProfileTransportSecurity(t *testing.T) {
	for _, tc := range []struct {
		address  string
		security string
		rejected bool
	}{
		{"192.0.2.1", "none", true},
		{"192.0.2.1", "tls", false},
		{"127.0.0.1", "none", false},
	} {
		t.Run(tc.address+"/"+tc.security, func(t *testing.T) {
			config := fmt.Sprintf(`{"outbounds":[{"protocol":"vless","tag":"proxy",
				"settings":{"vnext":[{"address":%q,"port":443,"users":[
					{"id":"00000000-0000-4000-8000-000000000001","encryption":"none"}
				]}]},"streamSettings":{"security":%q}}]}`, tc.address, tc.security)
			err := ValidateProfileConfig(config)
			if tc.rejected {
				if err == nil || !strings.Contains(err.Error(), "vless without TLS or other encryption is prohibited") {
					t.Fatalf("expected VLESS transport security error, got %v", err)
				}
			} else if err != nil {
				t.Fatalf("expected valid configuration, got %v", err)
			}
		})
	}
}
