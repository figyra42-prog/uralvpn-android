package conf

import (
	"encoding/json"
	"strings"
	"testing"
)

func TestUralLegacyOutboundSettings(t *testing.T) {
	cases := []struct {
		name     string
		protocol string
		input    string
		legacy   string
		check    string
	}{
		{
			name:     "vless",
			protocol: "vless",
			input:    `{"vnext":[{"address":"192.0.2.1","port":443,"users":[{"id":"00000000-0000-4000-8000-000000000001","flow":"xtls-rprx-vision","encryption":"none"}]}]}`,
			legacy:   "vnext",
			check:    "xtls-rprx-vision",
		},
		{
			name:     "vless-missing-encryption",
			protocol: "vless",
			input:    `{"vnext":[{"address":"192.0.2.1","port":443,"users":[{"id":"00000000-0000-4000-8000-000000000001"}]}]}`,
			legacy:   "vnext",
			check:    `"encryption":"none"`,
		},
		{
			name:     "vless-flat-missing-encryption",
			protocol: "vless",
			input:    `{"address":"192.0.2.1","port":443,"id":"00000000-0000-4000-8000-000000000001"}`,
			legacy:   "vnext",
			check:    `"encryption":"none"`,
		},
		{
			name:     "vmess",
			protocol: "vmess",
			input:    `{"vnext":[{"address":"192.0.2.1","port":443,"users":[{"id":"00000000-0000-4000-8000-000000000001","security":"auto"}]}]}`,
			legacy:   "vnext",
			check:    "192.0.2.1",
		},
		{
			name:     "trojan",
			protocol: "trojan",
			input:    `{"servers":[{"address":"192.0.2.1","port":443,"password":"secret"}]}`,
			legacy:   "servers",
			check:    "secret",
		},
		{
			name:     "shadowsocks",
			protocol: "shadowsocks",
			input:    `{"servers":[{"address":"192.0.2.1","port":443,"method":"aes-256-gcm","password":"secret"}]}`,
			legacy:   "servers",
			check:    "aes-256-gcm",
		},
		{
			name:     "socks",
			protocol: "socks",
			input:    `{"servers":[{"address":"192.0.2.1","port":1080,"users":[{"user":"u","pass":"p"}]}]}`,
			legacy:   "servers",
			check:    `"user":"u"`,
		},
		{
			name:     "http",
			protocol: "http",
			input:    `{"servers":[{"address":"192.0.2.1","port":8080,"users":[{"user":"u","pass":"p"}]}]}`,
			legacy:   "servers",
			check:    `"pass":"p"`,
		},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			out := uralMigrateLegacyOutboundSettings(tc.protocol, []byte(tc.input))
			var root map[string]json.RawMessage
			if err := json.Unmarshal(out, &root); err != nil {
				t.Fatalf("invalid result: %v", err)
			}
			if _, ok := root[tc.legacy]; ok {
				t.Fatalf("legacy key %q was not removed: %s", tc.legacy, out)
			}
			if _, ok := root["address"]; !ok {
				t.Fatalf("address missing: %s", out)
			}
			if string(out) == tc.input || !strings.Contains(string(out), tc.check) {
				t.Fatalf("unexpected result: %s", out)
			}
		})
	}
}

