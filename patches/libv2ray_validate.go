package libv2ray

import (
	"strings"

	coreserial "github.com/xtls/xray-core/infra/conf/serial"
)

// ValidateProfileConfig builds the config without starting Xray or opening listeners.
func ValidateProfileConfig(config string) error {
	_, err := coreserial.LoadJSONConfig(strings.NewReader(config))
	return err
}
