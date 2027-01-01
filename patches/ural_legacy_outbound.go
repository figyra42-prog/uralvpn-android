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
	changed := false
	if nestedRaw, ok := root[legacyKey]; ok {
		var entries []map[string]json.RawMessage
		if err := json.Unmarshal(nestedRaw, &entries); err != nil || len(entries) != 1 {
			return raw
		}
		entry := entries[0]
		delete(root, legacyKey)
		changed = true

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
			if len(users) != 1 {
				return raw
			}
			for _, key := range []string{"id", "flow", "encryption", "security", "level", "email", "experiments"} {
				copyField(root, users[0], key)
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
			if len(users) > 1 {
				return raw
			}
			if len(users) == 1 {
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
	}

	// Xray 26.12 requires an explicit VLESS "encryption" value, while older
	// configs could omit it (the old core treated an empty value as "none").
	if protocol == "vless" {
		missing := false
		if value, ok := root["encryption"]; !ok {
			missing = true
		} else {
			var enc string
			if err := json.Unmarshal(value, &enc); err != nil || enc == "" {
				missing = true
			}
		}
		if missing {
			root["encryption"] = json.RawMessage(`"none"`)
			changed = true
		}
	}
	if !changed {
		return raw
	}

	out, err := json.Marshal(root)
	if err != nil {
		return raw
	}
	return out
}
