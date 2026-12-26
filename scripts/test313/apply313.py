import pathlib,sys
r=pathlib.Path(sys.argv[1]);here=pathlib.Path(__file__).parent
src='V2rayNG/app/src/main/java/com/v2ray/ang/'
def change(path, old, new):
 p=r/path;s=p.read_text()
 if s.count(old)!=1:raise SystemExit('TEST313 source changed: '+path+' '+old[:90])
 p.write_text(s.replace(old,new,1))
for name in ['UralRuleLocationRebind.kt']:
 (r/src/'handler'/name).write_text((here/name).read_text())
for name in ['UralRuleLocationRebindTest.kt','UralRuleMissingLocationsTest.kt']:
 (r/'V2rayNG/app/src/test/java/com/v2ray/ang/handler'/name).write_text((here/name).read_text())
loc=src+'handler/UralRuleLocations.kt'
change(loc, 'import com.v2ray.ang.core.CoreConfigManager', '''import com.v2ray.ang.core.CoreConfigManager
import com.v2ray.ang.AppConfig
import com.v2ray.ang.dto.entities.ProfileItem
import com.v2ray.ang.util.JsonUtil
import com.v2ray.ang.util.LogUtil''')
change(loc, '    const val PREFIX = "ural-location:"', '''    const val PREFIX = "ural-location:"
    private const val BINDINGS = "ural_rule_location_bindings_v1"

    private fun bindings(): MutableMap<String, String> {
        val raw = MmkvManager.decodeSettingsString(BINDINGS).orEmpty()
        if (raw.isBlank()) return mutableMapOf()
        return try {
            val obj = JsonUtil.parseString(raw)?.asJsonObject ?: return mutableMapOf()
            obj.entrySet().associate { it.key to it.value.asString }.toMutableMap()
        } catch (e: Exception) {
            LogUtil.e(AppConfig.TAG, "Rule locations: cannot read replacement bindings", e)
            mutableMapOf()
        }
    }

    internal fun resolveAlias(id: String, aliases: Map<String, String>): String? {
        val seen = mutableSetOf<String>()
        var current = id
        while (true) {
            if (!seen.add(current) || seen.size > 64) return null
            current = aliases[current] ?: return current
        }
    }

    fun editableIds(target: String): List<String> {
        val aliases = bindings()
        return ids(target).map { resolveAlias(it, aliases) ?: it }
    }

    /** Publish bindings only after the new profile payloads and index exist, before old payload deletion.
     * On a failed binding write the old referenced payloads are retained, so no reference is lost.
     */
    internal fun rebindBeforeRemoval(
        profiles: Map<String, ProfileItem>, rawConfigs: Map<String, String>,
        subscriptionId: String, removing: Set<String>,
    ): Set<String> {
        if (removing.isEmpty()) return emptySet()
        val references = MmkvManager.decodeRoutingRulesets().orEmpty()
            .flatMap { ids(it.outboundTag) }.toSet()
        val before = bindings()
        val after = before.filterKeys { it in references }.toMutableMap()
        val retainedForRules = mutableSetOf<String>()
        var changed = false
        for (reference in references) {
            val current = resolveAlias(reference, before) ?: continue
            val old = MmkvManager.decodeServerConfig(current) ?: continue
            if (old.subscriptionId != subscriptionId || old.manual || current in profiles) continue
            if (current in removing) retainedForRules.add(current)
            val next = UralRuleLocationRebind.replacement(old, MmkvManager.decodeServerRaw(current),
                profiles, rawConfigs, subscriptionId)
            if (next != null && next != reference) after[reference] = next else after.remove(reference)
            changed = true
        }
        if (!changed && before == after) return emptySet()
        if (!MmkvManager.encodeSettings(BINDINGS, JsonUtil.toJson(after))) {
            LogUtil.e(AppConfig.TAG, "Rule locations: binding write failed; retaining referenced profiles", IllegalStateException("MMKV write failed"))
            return retainedForRules
        }
        return emptySet()
    }''')
change(loc, '    fun label(target: String): String = ids(target).joinToString(" → ") {', '    fun label(target: String): String = editableIds(target).joinToString(" → ") {')
change(loc, '        applyTargets(root, targets) { guid -> CoreConfigManager.ruleLocationConfig(context, guid) }', '''        val aliases = bindings()
        applyTargets(root, targets) { reference ->
            val guid = resolveAlias(reference, aliases)
            if (guid == null || MmkvManager.decodeServerConfig(guid) == null) null else {
                try { CoreConfigManager.ruleLocationConfig(context, guid) }
                catch (e: IllegalStateException) {
                    // A subscription update may finish between resolution and config generation.
                    if (MmkvManager.decodeServerConfig(guid) == null) null else throw e
                }
            }
        }''')
change(loc, 'build: (String) -> JsonObject)', 'build: (String) -> JsonObject?)')
change(loc, '            require(ids.isNotEmpty()) { "Не выбрана локация для правила" }\n            val members = ids.mapIndexed { rank, guid ->\n                val config = build(guid)', '''            val members = ids.mapIndexedNotNull { rank, guid ->
                val config = build(guid) ?: return@mapIndexedNotNull null''')
change(loc, '            for (element in matched) {', '''            if (members.isEmpty()) {
                // Isolate only this rule's matched traffic; a missing location must not stop the VPN
                // or silently send traffic through a different/direct outbound.
                val blocked = "ural_rule_missing_$group"
                require(used.add(blocked)) { "Duplicate missing-rule tag" }
                outbounds.add(JsonObject().apply {
                    addProperty("tag", blocked)
                    addProperty("protocol", "blackhole")
                })
                matched.forEach { it.asJsonObject.addProperty("outboundTag", blocked) }
                continue
            }
            for (element in matched) {''')
mmkv=src+'handler/MmkvManager.kt'
change(mmkv, '            removeProfilePayloads(removablePayloads)', '''            val keepRulePayloads = UralRuleLocations.rebindBeforeRemoval(
                profiles, rawConfigs, subscriptionId, removablePayloads,
            )
            removeProfilePayloads(removablePayloads - keepRulePayloads)''')
ui=r/src/'ui/routing/UralRulesActivity.kt';s=ui.read_text()
anchor='UralRuleLocations.ids(rule?.outboundTag.orEmpty())'
if s.count(anchor)!=3:raise SystemExit('Unexpected rule editor ID readers')
ui.write_text(s.replace(anchor,'UralRuleLocations.editableIds(rule?.outboundTag.orEmpty())'))
# Add native-backed, emulator-only config generation regression. It is absent from release APKs.
debug=r/'V2rayNG/app/src/debug'
(debug/'java/com/v2ray/ang/handler').mkdir(parents=True,exist_ok=True)
(debug/'java/com/v2ray/ang/handler/RuleBinding313SmokeActivity.kt').write_text((here/'RuleBinding313SmokeActivity.kt').read_text())
(debug/'AndroidManifest.xml').write_text('''<manifest xmlns:android="http://schemas.android.com/apk/res/android"><application><activity android:name="com.v2ray.ang.handler.RuleBinding313SmokeActivity" android:exported="false" /></application></manifest>''')
print('TEST313_SUBSCRIPTION_RULE_BINDINGS_APPLIED')
