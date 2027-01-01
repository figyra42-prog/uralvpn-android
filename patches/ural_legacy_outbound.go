package conf

import (
	"encoding/json"
	"strings"
)

// uralMigrateLegacyOutboundSettings converts the legacy vnext/servers outbound
// settings used by Remnawave subscriptions and v2rayNG into the flat settings
// format required by Xray 26.12+.
func uralMigrateLegacyOutboundSettings(protocol string, raw []byte) []byte {
	protocol = strings.ToLower(strings.TrimSpace(protocol))
	legacyKey := ""
	switch protocol {
	case "vless", "vmess":
		legacyKey = "vnext"
	case "trojan", "shadowsocks", "socks", "http":
		legacyKey = "servers"
	default:
		return raw
	}

	var root map[string]json.RawMessage
	if err := json.Unmarshal(raw, &root); err != nil || root == nil {
		return raw
	}
	nestedRaw, ok := root[legacyKey]
	if !ok {
		return raw
	}
	var entries []map[string]json.RawMessage
	if err := json.Unmarshal(nestedRaw, &entries); err != nil || len(entries) == 0 {
		return raw
	}
	entry := entries[0]
	delete(root, legacyKey)

	copyField := func(dst, src map[string]json.RawMessage, key string) {
		if value, ok := src[key]; ok {
			if _, exists := dst[key]; !exists {
				dst[key] = value
			}
		}
	}
	copyField(root, entry, "address")
	copyField(root, entry, "port")

	switch protocol {
	case "vless", "vmess":
		var users []map[string]json.RawMessage
		if value, ok := entry["users"]; ok {
			_ = json.Unmarshal(value, &users)
		}
		if len(users) > 0 {
			for _, key := range []string{"id", "flow", "encryption", "security", "level", "email", "experiments"} {
				copyField(root, users[0], key)
			}
		}
		for _, key := range []string{"level", "email"} {
			copyField(root, entry, key)
		}
	case "trojan":
		for _, key := range []string{"password", "level", "email"} {
			copyField(root, entry, key)
		}
	case "shadowsocks":
		for _, key := range []string{"method", "password", "level", "email"} {
			copyField(root, entry, key)
		}
	case "socks", "http":
		for _, key := range []string{"level", "email", "user", "pass"} {
			copyField(root, entry, key)
		}
		var users []map[string]json.RawMessage
		if value, ok := entry["users"]; ok {
			_ = json.Unmarshal(value, &users)
		}
		if len(users) > 0 {
			for _, key := range []string{"user", "pass", "level", "email"} {
				copyField(root, users[0], key)
			}
		}
		if protocol == "http" {
			if value, ok := entry["headers"]; ok {
				if _, exists := root["headers"]; !exists {
					root["headers"] = value
				}
			}
		}
	}

	out, err := json.Marshal(root)
	if err != nil {
		return raw
	}
	return out
}
