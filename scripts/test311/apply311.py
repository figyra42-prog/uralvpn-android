import pathlib,sys
r=pathlib.Path(sys.argv[1]); here=pathlib.Path(__file__).parent
def change(path,old,new):
 p=r/path;s=p.read_text()
 if s.count(old)!=1: raise SystemExit('Source changed: '+path+' '+old[:60])
 p.write_text(s.replace(old,new,1))
src='V2rayNG/app/src/main/java/com/v2ray/ang/'
for name in ['UralRuleLocations.kt','UralProxyHealth.kt']:
 (r/src/'handler'/name).write_text((here/name).read_text())
for name in ['UralRuleLocationsTest.kt','UralProxyHealthTest.kt']:
 (r/'V2rayNG/app/src/test/java/com/v2ray/ang/handler'/name).write_text((here/name).read_text())
core=src+'core/CoreConfigManager.kt'
change(core,'    private var initConfigCache: String? = null', '''    internal fun ruleLocationConfig(context: Context, guid: String): JsonObject {
        val profile = MmkvManager.decodeServerConfig(guid) ?: error("Локация правила удалена")
        require(!UralSimulation.isBlocked(profile)) { "Локация правила недоступна" }
        if (profile.configType == EConfigType.CUSTOM) {
            val raw = MmkvManager.decodeServerRaw(guid) ?: error("Нет конфигурации локации")
            return JsonUtil.parseString(UralSimulation.applyToCustomConfig(raw, profile.remarks))?.asJsonObject
                ?: error("Некорректная конфигурация локации")
        }
        require(profile.configType != EConfigType.POLICYGROUP) { "Выберите отдельную локацию" }
        val ctx = CoreConfigContextBuilder.build(context, guid) ?: error("Не удалось построить локацию правила")
        val config = initV2rayConfig(ctx)
        config.outbounds.clear()
        buildOutbounds(ctx.resolvedOutbounds.first(), true, mutableSetOf(), config, mutableMapOf(), mutableListOf())
        return JsonUtil.parseString(JsonUtil.toJson(config))!!.asJsonObject
    }

    private var initConfigCache: String? = null''')
# Insert at both final JSON assembly paths, after existing user rule construction.
p=r/core;s=p.read_text();anchor='        UralEndpointHosts.apply(json)'
if s.count(anchor)!=2: raise SystemExit('Unexpected endpoint apply sites')
s=s.replace(anchor,'        com.v2ray.ang.handler.UralRuleLocations.apply(json, configContext.context)\n'+anchor)
p.write_text(s)
change(core,'            && outboundTag !in AppConfig.BUILTIN_OUTBOUND_TAGS','            && !outboundTag.startsWith(com.v2ray.ang.handler.UralRuleLocations.PREFIX)\n            && outboundTag !in AppConfig.BUILTIN_OUTBOUND_TAGS')
change(core,'                    rule.process = uids.ifEmpty { null }','                    require(uids.isNotEmpty()) { "Приложение из правила не установлено" }\n                    rule.process = uids')
change(core,'        } else {\n            rule.process = null\n        }','        } else {\n            require(rule.process.isNullOrEmpty()) { "Правила приложений требуют встроенный Xray TUN или root" }\n            rule.process = null\n        }')
change(src+'core/CoreConfigContextBuilder.kt','                .filter { tag -> tag !in AppConfig.BUILTIN_OUTBOUND_TAGS }','                .filter { tag -> tag !in AppConfig.BUILTIN_OUTBOUND_TAGS && !tag.startsWith(com.v2ray.ang.handler.UralRuleLocations.PREFIX) }')
user=src+'handler/UralUserRouting.kt'
change(user,'else -> findOutboundTag(root, item.outboundTag)?.let { RoutingTarget(outboundTag = it) } ?: proxyTarget','else -> if (item.outboundTag.startsWith(UralRuleLocations.PREFIX)) RoutingTarget(outboundTag = item.outboundTag)\n                    else findOutboundTag(root, item.outboundTag)?.let { RoutingTarget(outboundTag = it) } ?: proxyTarget')
change(user,'        item.port?.takeIf', '''        item.process?.takeIf { it.isNotEmpty() }?.let { packages ->
            require(SettingsManager.canUseProcessRouting()) { "Правила приложений требуют встроенный Xray TUN или root" }
            add("process", JsonArray().apply { packages.forEach { add(it) } })
        }
        item.port?.takeIf''')
# Native snapshot publication runs in the daemon and does not reset traffic counters.
manager=src+'core/CoreServiceManager.kt'
change(manager,'caps?.hasTransport(NetworkCapabilities.TRANSPORT_VPN) == false &&','caps != null && !caps.hasTransport(NetworkCapabilities.TRANSPORT_VPN) &&')
change(manager,'    fun queryAllOutboundTrafficStats(): List<OutboundTrafficStat> {','''    private fun publishProxyHealth(): com.v2ray.ang.handler.UralProxyHealth.Sample? {
        if (!isRunning()) return null
        runCatching { com.v2ray.ang.handler.UralProxyHealth.publish(coreController.queryUralProxyHealth()) }
        return com.v2ray.ang.handler.UralProxyHealth.read()
    }

    fun queryAllOutboundTrafficStats(): List<OutboundTrafficStat> {
        publishProxyHealth()''')
change(manager,'                ready = {','                health = { publishProxyHealth() },\n                ready = {')
watch=src+'service/UralWatchdog.kt'
change(watch,'    private var canCheck: () -> Boolean = { true }','''    private var canCheck: () -> Boolean = { true }
    private var health: () -> com.v2ray.ang.handler.UralProxyHealth.Sample? = { null }
    private var healthMark: com.v2ray.ang.handler.UralProxyHealth.Sample? = null''')
change(watch,'        ready: () -> Boolean = { true },','        ready: () -> Boolean = { true },\n        health: () -> com.v2ray.ang.handler.UralProxyHealth.Sample? = { null },')
change(watch,'        canCheck = ready','        canCheck = ready\n        this.health = health\n        healthMark = null')
change(watch,'        canCheck = { true }','        canCheck = { true }\n        health = { null }\n        healthMark = null')
change(watch,'        if (!checking.compareAndSet(false, true)) return','''        if (!checking.compareAndSet(false, true)) return''')
change(watch,'        try {\n            val alive = try {','''        try {
            val now = health()
            val delta = com.v2ray.ang.handler.UralProxyHealth.delta(healthMark, now)
            healthMark = now
            if (com.v2ray.ang.handler.UralProxyHealth.served(delta)) {
                failures.reset()
                return
            }
            val alive = try {''')
p=r/watch; s=p.read_text()
s=s.replace('if (!canCheck()) {\n            failures.reset()', 'if (!canCheck()) {\n            healthMark = null\n            failures.reset()')
s=s.replace('if (!canCheck()) {\n                failures.reset()', 'if (!canCheck()) {\n                healthMark = null\n                failures.reset()')
p.write_text(s)
# Smart selection uses per-core response evidence instead of Android UID totals,
# which also include direct traffic, subscriptions and probe connections.
smart=src+'service/UralSmartSelectService.kt'
change(smart,'    private var lastTrafficBaselineBytes: Long? = null','    private var healthMark: com.v2ray.ang.handler.UralProxyHealth.Sample? = null')
start='''                        val current = trafficBytes()
                        val baseline = lastTrafficBaselineBytes
                        if (current != null && baseline != null) (current - baseline).coerceAtLeast(0L) else null'''
change(smart,start,'''                        val nowHealth = com.v2ray.ang.handler.UralProxyHealth.read()
                        val healthDelta = com.v2ray.ang.handler.UralProxyHealth.delta(healthMark, nowHealth)
                        when {
                            healthDelta == null -> null
                            com.v2ray.ang.handler.UralProxyHealth.served(healthDelta) -> UralSmartSelectGate.SERVED_BYTES
                            healthDelta.tried == 0L && healthDelta.bytes == 0L -> 0L
                            else -> UralSmartSelectGate.IDLE_BYTES + 1L
                        }''')
change(smart,'        lastTrafficBaselineBytes = trafficBytes()','        healthMark = com.v2ray.ang.handler.UralProxyHealth.read()')
# A missing preference defaults to profile DNS; an explicit system choice survives.
direct=r/'release/uralvpn-direct-dns.py';s=direct.read_text()
s=s.replace('decodeSettingsBool(UralDirectDns.KEY, false)', 'decodeSettingsBool(UralDirectDns.KEY, true)')
direct.write_text(s)
trace=r/src/'handler/UralCoreTrace.kt'
if trace.exists():
 s=trace.read_text().replace('UralVPN core trace test308', 'UralVPN core trace ${com.v2ray.ang.BuildConfig.VERSION_NAME} (${com.v2ray.ang.BuildConfig.VERSION_CODE})')
 trace.write_text(s)

# Rule editor: stable profile IDs, ordered primary + two optional reserves.
ui=src+'ui/routing/UralRulesActivity.kt'
change(ui,'import androidx.compose.ui.Alignment','import androidx.compose.ui.platform.LocalContext\nimport androidx.compose.foundation.verticalScroll\nimport androidx.compose.foundation.rememberScrollState\nimport com.v2ray.ang.handler.UralRuleLocations\nimport com.v2ray.ang.handler.MmkvManager\nimport com.v2ray.ang.handler.SettingsManager\nimport androidx.compose.ui.Alignment')
change(ui,'    else -> rule.outboundTag','    else -> if (rule.outboundTag.startsWith(UralRuleLocations.PREFIX)) UralRuleLocations.label(rule.outboundTag) else rule.outboundTag')
change(ui,'mutableStateOf(if (!rule?.domain.isNullOrEmpty()) 0 else if (!rule?.ip.isNullOrEmpty()) 1 else 0)','mutableStateOf(if (!rule?.process.isNullOrEmpty()) 2 else if (!rule?.domain.isNullOrEmpty()) 0 else if (!rule?.ip.isNullOrEmpty()) 1 else 0)')
change(ui,'(rule?.domain ?: rule?.ip).orEmpty()', '(rule?.domain ?: rule?.ip ?: rule?.process).orEmpty()')
change(ui,'                else -> 0\n            }','                else -> if (rule?.outboundTag?.startsWith(UralRuleLocations.PREFIX) == true) 3 else 0\n            }')
change(ui,'        stringResource(R.string.rules_type_ip)\n    )','        stringResource(R.string.rules_type_ip),\n        stringResource(R.string.rule311_apps)\n    )')
change(ui,'        stringResource(R.string.rules_action_block)\n    )','        stringResource(R.string.rules_action_block),\n        stringResource(R.string.rule311_locations)\n    )')
change(ui,'    val outboundTags = listOf("direct", "proxy", "block")','''    val outboundTags = listOf("direct", "proxy", "block")
    val context = LocalContext.current
    val locations = remember {
        MmkvManager.decodeAllServerList().mapNotNull { id ->
            val profile = MmkvManager.decodeServerConfig(id) ?: return@mapNotNull null
            runCatching {
                val config = com.v2ray.ang.core.CoreConfigManager.ruleLocationConfig(context, id)
                UralRuleLocations.importOutbounds(config, "ural_rule_preview")
                id to profile.remarks
            }.getOrNull()
        }
    }
    val none = stringResource(R.string.rule311_none)
    val options = listOf("" to none) + locations.map { (id, name) -> id to "$name · ${id.takeLast(6)}" }
    var first by rememberSaveable(rule?.id) { mutableStateOf(UralRuleLocations.ids(rule?.outboundTag.orEmpty()).getOrNull(0).orEmpty()) }
    var second by rememberSaveable(rule?.id) { mutableStateOf(UralRuleLocations.ids(rule?.outboundTag.orEmpty()).getOrNull(1).orEmpty()) }
    var third by rememberSaveable(rule?.id) { mutableStateOf(UralRuleLocations.ids(rule?.outboundTag.orEmpty()).getOrNull(2).orEmpty()) }
    val valid = (actionIndex != 3 || options.any { it.first == first && first.isNotEmpty() }) &&
        (typeIndex != 2 || SettingsManager.canUseProcessRouting()) && values.split('\\n', ',', ' ').any { it.isNotBlank() }
''')
change(ui,'        text = {\n            Column {','        text = {\n            Column(modifier = Modifier.verticalScroll(rememberScrollState())) {')
anchor='''                        actionIndex = actionOptions.indexOf(selected).coerceAtLeast(0)
                    }
                )'''
change(ui,anchor,anchor+'''
                if (actionIndex == 3) {
                    FormDropdownField(label = stringResource(R.string.rule311_primary), value = options.firstOrNull { it.first == first }?.second ?: none,
                        options = options.map { it.second }, onValueChange = { value -> first = options.first { it.second == value }.first })
                    FormDropdownField(label = stringResource(R.string.rule311_reserve1), value = options.firstOrNull { it.first == second }?.second ?: none,
                        options = options.map { it.second }, onValueChange = { value -> second = options.first { it.second == value }.first })
                    FormDropdownField(label = stringResource(R.string.rule311_reserve2), value = options.firstOrNull { it.first == third }?.second ?: none,
                        options = options.map { it.second }, onValueChange = { value -> third = options.first { it.second == value }.first })
                    Text(stringResource(R.string.rule311_hint), style = MaterialTheme.typography.bodySmall)
                }
                if (typeIndex == 2) Text(stringResource(R.string.rule311_apps_hint), style = MaterialTheme.typography.bodySmall)
''')
change(ui,'val target = outboundTags[actionIndex.coerceIn(outboundTags.indices)]','val target = if (actionIndex == 3) UralRuleLocations.encode(listOf(first, second, third)) else outboundTags[actionIndex.coerceIn(outboundTags.indices)]')
change(ui,'                            ip = if (typeIndex == 1) entries else null,','                            ip = if (typeIndex == 1) entries else null,\n                            process = if (typeIndex == 2) entries else null,\n                            port = rule?.port, network = rule?.network, protocol = rule?.protocol,')
change(ui,'                Text(stringResource(R.string.acc_save))','                Text(stringResource(R.string.acc_save))')
# Target this dialog only, not the import/other save buttons introduced by earlier patches.
p=r/ui;s=p.read_text();pos=s.index('private fun RuleEditorDialog(');before=s[:pos];tail=s[pos:]
tail=tail.replace('''            TextButton(
                onClick = {''','''            TextButton(
                enabled = valid,
                onClick = {''',1);p.write_text(before+tail)
for locale,strings in {
 'values': ['Applications','Location and reserves','Not selected','Primary location','Reserve 1','Reserve 2','New connections use the first available location in this order. Checks run about every 30 seconds; existing connections stay in place. Choose individual locations, not JSON autopilots.','Enter Android package names, one per line. Requires built-in Xray TUN or root.'],
 'values-ru': ['Приложения','Локация и резервы','Не выбрана','Основная локация','Резерв 1','Резерв 2','Новые соединения идут через первую доступную локацию по порядку. Проверки — примерно раз в 30 секунд; существующие соединения сохраняются. Выбирайте отдельные локации, а не JSON-автопилоты.','Введите имена пакетов Android, по одному в строке. Нужен встроенный Xray TUN или root.']
}.items():
 names=['apps','locations','none','primary','reserve1','reserve2','hint','apps_hint']
 (r/'V2rayNG/app/src/main/res'/locale/'ural311.xml').write_text('<resources>\n'+''.join(f'    <string name="rule311_{n}">{v}</string>\n' for n,v in zip(names,strings))+'</resources>\n')
print('TEST311_ANDROID_FEATURES_APPLIED')
