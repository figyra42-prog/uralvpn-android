import pathlib, sys
r = pathlib.Path(sys.argv[1])
here = pathlib.Path(__file__).parent
src = 'V2rayNG/app/src/main/java/com/v2ray/ang/'
def change(path, old, new):
    p = r/path
    s = p.read_text()
    if s.count(old) != 1:
        raise SystemExit('TEST314 source changed: '+path+' '+old[:100])
    p.write_text(s.replace(old, new, 1))

for name in ['UralAppRouting.kt']:
    (r/src/'core'/name).write_text((here/name).read_text())
tests = r/'V2rayNG/app/src/test/java/com/v2ray/ang/core'
tests.mkdir(parents=True, exist_ok=True)
(tests/'UralAppRoutingTest.kt').write_text((here/'UralAppRoutingTest.kt').read_text())

core = src+'core/CoreConfigManager.kt'
p=r/core
s=p.read_text()
start=s.index('    fun getV2rayConfig4Speedtest(')
end=s.index('    /**',start+10)
section=s[start:end].replace('buildV2rayCustomConfig(configContext)','buildV2rayCustomConfig(configContext, forSpeedtest = true)').replace('buildUnifiedConfig(configContext)','buildUnifiedConfig(configContext, forSpeedtest = true)').replace('toConfigResult(configContext, v2rayConfig)','toConfigResult(configContext, v2rayConfig, forSpeedtest = true)')
s=s[:start]+section+s[end:]
p.write_text(s)
change(core,'private fun buildV2rayCustomConfig(configContext: CoreConfigContext): ConfigResult {','private fun buildV2rayCustomConfig(configContext: CoreConfigContext, forSpeedtest: Boolean = false): ConfigResult {')
change(core,'            proxyText = MmkvManager.decodeSettingsString(AppConfig.PREF_URALVPN_PROXY_DOMAINS).orEmpty(),\n        )','            proxyText = MmkvManager.decodeSettingsString(AppConfig.PREF_URALVPN_PROXY_DOMAINS).orEmpty(),\n            forSpeedtest = forSpeedtest,\n        )')
change(core,'        if (!needTun()) {','''        if (forSpeedtest) {
            // Probe cores must never attach to the live VPN's TUN descriptor.
            json.getAsJsonArray("inbounds")?.let { inbounds ->
                val safe = JsonArray()
                inbounds.filter { it.asJsonObject.get("protocol")?.asString != "tun" }.forEach { safe.add(it) }
                json.add("inbounds", safe)
            }
            return ConfigResult(true, configContext.guid, JsonUtil.toJsonPretty(json) ?: "")
        }
        if (!needTun()) {
            UralAppRouting.prepare(json) { packages -> PackageUidResolver.packageNamesToUids(context, packages) }''')
# The old custom loop silently left unresolved package names in a valid-looking config.
start=p.read_text().index('        // Check whether package names need to be replaced with UIDs')
s=p.read_text();end=s.index('        // check if tun inbound exists',start)
s=s[:start]+s[end:];p.write_text(s)
change(core,'        return JsonUtil.toJsonPretty(json)?.let { ConfigResult(true, configContext.guid, it) } ?: result\n    }','        UralAppRouting.prepare(json) { packages -> PackageUidResolver.packageNamesToUids(context, packages) }\n        return JsonUtil.toJsonPretty(json)?.let { ConfigResult(true, configContext.guid, it) } ?: result\n    }')
change(core,'private fun buildUnifiedConfig(configContext: CoreConfigContext): V2rayConfig {','private fun buildUnifiedConfig(configContext: CoreConfigContext, forSpeedtest: Boolean = false): V2rayConfig {')
change(core,'configureRouting(configContext, v2rayConfig, policyGroupBalancerTags)','configureRouting(configContext, v2rayConfig, policyGroupBalancerTags, forSpeedtest)')
change(core,'    private fun configureRouting(\n        configContext: CoreConfigContext,\n        v2rayConfig: V2rayConfig,\n        policyGroupBalancerTags: Map<String, String>\n    ) {','    private fun configureRouting(\n        configContext: CoreConfigContext,\n        v2rayConfig: V2rayConfig,\n        policyGroupBalancerTags: Map<String, String>,\n        forSpeedtest: Boolean,\n    ) {')
change(core,'        rulesetItems?.forEach { key ->\n            appendRoutingUserRule','''        rulesetItems?.forEach { key ->
            if (forSpeedtest && (!key.process.isNullOrEmpty() || key.outboundTag.startsWith(com.v2ray.ang.handler.UralRuleLocations.PREFIX))) return@forEach
            appendRoutingUserRule''')
change(core,'private fun toConfigResult(configContext: CoreConfigContext, v2rayConfig: V2rayConfig): ConfigResult {','private fun toConfigResult(configContext: CoreConfigContext, v2rayConfig: V2rayConfig, forSpeedtest: Boolean = false): ConfigResult {')
s=p.read_text();anchor='        com.v2ray.ang.handler.UralRuleLocations.apply(json, configContext.context)'
assert s.count(anchor)==2
s=s.replace(anchor,'        if (!forSpeedtest) com.v2ray.ang.handler.UralRuleLocations.apply(json, configContext.context)')
pos=s.index('    private fun toConfigResult(')
s=s[:pos]+s[pos:].replace('        UralEndpointHosts.apply(json)','''        if (!forSpeedtest) UralAppRouting.prepare(json) { packages ->
            PackageUidResolver.packageNamesToUids(configContext.context, packages)
        }
        UralEndpointHosts.apply(json)''',1)
p.write_text(s)

user=src+'handler/UralUserRouting.kt'
change(user,'fun apply(root: JsonObject, directText: String, proxyText: String) {','fun apply(root: JsonObject, directText: String, proxyText: String, forSpeedtest: Boolean = false) {')
change(user,'        applyRuleSets(root, rules)','        applyRuleSets(root, rules, forSpeedtest)')
change(user,'private fun applyRuleSets(root: JsonObject, rules: JsonArray) {','private fun applyRuleSets(root: JsonObject, rules: JsonArray, forSpeedtest: Boolean) {')
change(user,'        for (item in items) {','''        for (item in items) {
            if (forSpeedtest && (!item.process.isNullOrEmpty() || item.outboundTag.startsWith(UralRuleLocations.PREFIX))) continue''')

change(src+'handler/SettingsManager.kt','''        // Must have route only enabled
        if (MmkvManager.decodeSettingsBool(AppConfig.PREF_ROUTE_ONLY_ENABLED, false) == false) {
            return false
        }
''','''        // CoreConfigManager enforces routeOnly on the runtime inbounds whenever
        // process rules exist, including profiles saved before the editor gate.
''')

debug=r/'V2rayNG/app/src/debug'
(debug/'java/com/v2ray/ang/handler/RuleRouting314SmokeActivity.kt').write_text((here/'RuleRouting314SmokeActivity.kt').read_text())
m=debug/'AndroidManifest.xml'
m.write_text(m.read_text().replace('</application>','<activity android:name="com.v2ray.ang.handler.RuleRouting314SmokeActivity" android:exported="false" /></application>'))
