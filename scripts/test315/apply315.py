"""Apply saved routing changes to the daemon without waiting for MainActivity."""
import pathlib,sys
r=pathlib.Path(sys.argv[1]);here=pathlib.Path(__file__).parent
src=r/'V2rayNG/app/src/main/java/com/v2ray/ang'
p=src/'ui/routing/UralRulesViewModel.kt';s=p.read_text()
anchor='import com.v2ray.ang.core.CoreConfigManager'
assert s.count(anchor)==1
s=s.replace(anchor,anchor+'\nimport com.v2ray.ang.core.LauncherManager\nimport kotlinx.coroutines.sync.Mutex\nimport kotlinx.coroutines.sync.withLock')
anchor='    private var editorJob: Job? = null'
assert s.count(anchor)==1
s=s.replace(anchor,anchor+'\n    private val ruleWriteMutex = Mutex()')
s=s.replace('if (routeOnlyChange != null) SettingsChangeManager.makeRestartService()',
            'if (routeOnlyChange != null) LauncherManager.restartService(app)')
start=s.index('    fun setEnabled(')
s=s[:start]+'''    fun setEnabled(rule: RulesetItem, enabled: Boolean) {
        persist({ list -> list.map { if (it.id == rule.id) it.copy(enabled = enabled) else it } })
    }

    fun save(rule: RulesetItem) {
        persist({ current ->
            val list = current.toMutableList()
            val index = list.indexOfFirst { it.id == rule.id && it.id.isNotEmpty() }
            if (index >= 0) list[index] = rule else {
                val globalIndex = list.indexOfFirst { it.id == UralRulePresets.GLOBAL_ID }
                if (globalIndex >= 0) list.add(globalIndex, rule) else list.add(rule)
            }
            list
        }, { prepareEditor() })
    }

    fun delete(rule: RulesetItem) {
        persist({ list -> list.filterNot { it.id == rule.id } })
    }

    fun resetBuiltin(rule: RulesetItem) {
        val preset = UralRulePresets.presetFor(rule.id) ?: return
        persist({ list -> list.map { if (it.id == rule.id) preset.copy(enabled = it.enabled) else it } })
    }

    fun addRussia() {
        if (_rules.value.any { it.id == UralRulePresets.RUSSIA_ID }) {
            toastError(R.string.rules_russia_exists)
            return
        }
        persist({ current ->
            val list = current.toMutableList()
            if (list.none { it.id == UralRulePresets.RUSSIA_ID }) {
                val globalIndex = list.indexOfFirst { it.id == UralRulePresets.GLOBAL_ID }
                if (globalIndex >= 0) list.add(globalIndex, UralRulePresets.russia()) else list.add(UralRulePresets.russia())
            }
            list
        }, { toastSuccess(R.string.rules_russia_added) })
    }

    private fun persist(
        update: (List<RulesetItem>) -> List<RulesetItem>,
        onSaved: () -> Unit = {},
    ) {
        viewModelScope.launch {
            try {
                // Resolve each edit against the latest committed list, so fast toggles
                // or saves cannot overwrite a preceding edit with a stale UI snapshot.
                ruleWriteMutex.withLock {
                    val next = update(_rules.value)
                    withContext(Dispatchers.IO) {
                        MmkvManager.encodeRoutingRulesets(next.toMutableList())
                        check(MmkvManager.decodeRoutingRulesets().orEmpty() == next) {
                            "Routing rule persistence readback failed"
                        }
                    }
                    _rules.value = next
                    // This command only targets an existing daemon; a stopped VPN
                    // stays stopped. Do not leave a flag for MainActivity to consume.
                    LauncherManager.restartService(app)
                    onSaved()
                }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                LogUtil.e(AppConfig.TAG, "Rule editor: save/apply failed", e)
                toastError(R.string.toast_failure)
            }
        }
    }
}
'''
p.write_text(s)
fixture=r/'V2rayNG/app/src/debug/java/com/v2ray/ang/handler/RuleRouting314SmokeActivity.kt'
text=(here/'RuleRouting314SmokeActivity.kt').read_text()
anchor='                MmkvManager.encodeSettings(AppConfig.PREF_SIMULATE_BLOCK, false)'
assert text.count(anchor)==1
text=text.replace(anchor,anchor+'\n                MmkvManager.encodeSettings(AppConfig.PREF_URALVPN_FAKE_DNS_ENABLED, true)')
fixture.write_text(text)
tracker=src/'handler/UralActiveOutboundTracker.kt'
text=tracker.read_text()
old='''            if (tag.isEmpty() || tag == AppConfig.TAG_DIRECT || tag == AppConfig.TAG_BLOCKED || tag == "dns-out") {'''
new='''            // Imported app-rule exits have independent traffic. They must not
            // replace the primary autopilot tag used by the home-screen label.
            if (tag.isEmpty() || tag == AppConfig.TAG_DIRECT || tag == AppConfig.TAG_BLOCKED || tag == "dns-out" ||
                tag.startsWith("ural_rule_") || tag.startsWith("ural_dep_")) {'''
assert text.count(old)==1,'Active-outbound tracker source changed'
tracker.write_text(text.replace(old,new,1))
tests=r/'V2rayNG/app/src/test/java/com/v2ray/ang/handler/UralActiveOutboundTrackerTest.kt'
text=tests.read_text();end=text.rfind('}')
text=text[:end]+'''
    @Test
    fun appRuleTrafficKeepsAutopilotCountryAndDoesNotMaskRealFailover() {
        val tracker = UralActiveOutboundTracker()
        tracker.update(listOf(stat("auto-1", 50_000)), 1_000L)
        tracker.update(listOf(stat("ural_rule_000_000", 50_000_000),
            stat("ural_dep_ural_rule_000_000_1", 50_000_000), stat("auto-2", 200)), 3_000L)
        assertEquals("auto-1", tracker.activeTag)
        tracker.update(listOf(stat("auto-2", 100_000)), 5_000L)
        assertEquals("auto-2", tracker.activeTag)
    }

    @Test
    fun appRuleCannotBecomeThePrimaryAutopilotLocation() {
        val tracker = UralActiveOutboundTracker()
        tracker.update(listOf(stat("ural_rule_001_000", 50_000_000),
            stat("ural_rule_missing_0", 50_000), stat("ural_dep_ural_rule_001_000_1", 50_000_000)), 1_000L)
        assertNull(tracker.activeTag)
    }
'''+text[end:]
tests.write_text(text)
print('TEST315_LIVE_RULE_APPLY_AND_FAKE_DNS_REGRESSION_ENABLED')
