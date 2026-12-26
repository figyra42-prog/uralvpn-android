package com.v2ray.ang.handler

import android.os.Bundle
import android.util.Log
import androidx.activity.ComponentActivity
import androidx.lifecycle.lifecycleScope
import com.google.gson.JsonParser
import com.v2ray.ang.AppConfig
import com.v2ray.ang.core.CoreConfigManager
import com.v2ray.ang.core.CoreNativeManager
import com.v2ray.ang.dto.entities.ProfileItem
import com.v2ray.ang.dto.entities.RulesetItem
import com.v2ray.ang.enums.EConfigType
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import libv2ray.Libv2ray

/** Debug-only emulator harness: no screen, exported component, live endpoints or release code. */
class RuleBinding313SmokeActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        lifecycleScope.launch(Dispatchers.IO) {
            try {
                CoreNativeManager.initCoreEnv(applicationContext)
                val restore = intent.getBooleanExtra("restore", false)
                if (restore) verifyAfterRestart() else verify()
                Log.i("URAL313_SMOKE", if (restore)
                    "PASS subscription replacement, process restore, reserve survival, all missing isolation; native configs valid"
                    else "PHASE1_PASS replacement bindings saved and old payloads deleted")
            } catch (e: Exception) {
                Log.e("URAL313_SMOKE", "FAIL ${e.javaClass.simpleName}: ${e.message}", e)
            } finally { withContext(Dispatchers.Main) { finish() } }
        }
    }

    private fun raw(port: Int) = """{
      "inbounds":[{"tag":"socks","listen":"127.0.0.1","port":10808,"protocol":"socks","settings":{"auth":"noauth","udp":true}}],
      "outbounds":[{"tag":"proxy","protocol":"socks","settings":{"servers":[{"address":"127.0.0.1","port":$port}]}},
      {"tag":"direct","protocol":"freedom"},{"tag":"block","protocol":"blackhole"}],
      "routing":{"rules":[{"network":"tcp,udp","outboundTag":"proxy"}]}}
    """

    private fun profile(name: String, sub: String) = ProfileItem(
        configType = EConfigType.CUSTOM, subscriptionId = sub, remarks = name)

    private fun config() = CoreConfigManager.getV2rayConfig(applicationContext, "313-main").also {
        check(it.status) { "Android configuration generation failed: ${it.errorMessage}" }
        Libv2ray.validateProfileConfig(it.content)
    }.let { JsonParser.parseString(it.content).asJsonObject }

    private fun verify() {
        MmkvManager.encodeSettings(AppConfig.PREF_MODE, AppConfig.VPN)
        MmkvManager.encodeSettings(AppConfig.PREF_USE_HEV_TUNNEL, false)
        MmkvManager.encodeSettings(AppConfig.PREF_ROUTE_ONLY_ENABLED, true)
        MmkvManager.encodeSettings(AppConfig.PREF_SIMULATE_BLOCK, false)
        MmkvManager.encodeServerConfig("313-main", profile("Main fixture", "main-sub"))
        MmkvManager.encodeServerRaw("313-main", raw(19870))
        MmkvManager.setSelectServer("313-main")
        val sub = "313-sub"
        MmkvManager.saveServerProfiles(mapOf("313-a1" to profile("Primary", sub), "313-b1" to profile("Reserve", sub)),
            mapOf("313-a1" to raw(19871), "313-b1" to raw(19872)), sub, false)
        val target = UralRuleLocations.encode(listOf("313-a1", "313-b1"))
        MmkvManager.encodeRoutingRulesets(mutableListOf(
            UralRulePresets.lan().copy(enabled = false),
            UralRulePresets.russia().copy(enabled = false),
            RulesetItem(id = "313-rule", remarks = "Fixture app rule",
                process = listOf("com.android.settings"), outboundTag = target, enabled = true, locked = false),
            UralRulePresets.global(),
        ))
        config()
        MmkvManager.saveServerProfiles(mapOf("313-a2" to profile("Primary", sub), "313-b2" to profile("Reserve", sub)),
            mapOf("313-a2" to raw(19971), "313-b2" to raw(19972)), sub, false)
        check(MmkvManager.decodeServerConfig("313-a1") == null && MmkvManager.decodeServerConfig("313-b1") == null)
        check(UralRuleLocations.editableIds(target) == listOf("313-a2", "313-b2"))
        val replaced = config()
        val ports = replaced.getAsJsonArray("outbounds").mapNotNull { ob ->
            ob.asJsonObject.getAsJsonObject("settings")?.getAsJsonArray("servers")?.firstOrNull()
                ?.asJsonObject?.get("port")?.asInt
        }
        check(19971 in ports && 19972 in ports && 19871 !in ports && 19872 !in ports)
    }

    private fun verifyAfterRestart() {
        check(MmkvManager.decodeRoutingRulesets().orEmpty().any { it.id == "313-rule" && it.enabled }) {
            "Fixture rule did not survive normal app initialization"
        }
        check(UralRuleLocations.editableIds(UralRuleLocations.encode(listOf("313-a1", "313-b1"))) == listOf("313-a2", "313-b2"))
        check(MmkvManager.decodeServerConfig("313-a1") == null && MmkvManager.decodeServerConfig("313-b1") == null)
        config()
        val sub = "313-sub"
        // A second replacement removes the primary and rotates the reserve's GUID again.
        MmkvManager.saveServerProfiles(mapOf("313-b3" to profile("Reserve", sub)), mapOf("313-b3" to raw(20072)), sub, false)
        check(MmkvManager.decodeServerConfig("313-b2") == null)
        val reserve = config()
        check(reserve.getAsJsonArray("outbounds").any { it.asJsonObject.get("tag")?.asString == "ural_rule_000_001" })
        // The last location is actually deleted. VPN config remains valid; only matching rule traffic is blocked.
        MmkvManager.removeServer("313-b3")
        val missing = config()
        check(missing.getAsJsonArray("outbounds").any {
            it.asJsonObject.get("tag")?.asString == "ural_rule_missing_0" && it.asJsonObject.get("protocol")?.asString == "blackhole"
        })
        val rules = missing.getAsJsonObject("routing").getAsJsonArray("rules")
        check(rules.any { it.asJsonObject.get("outboundTag")?.asString == "proxy" })
        val isolated = rules.first { it.asJsonObject.get("outboundTag")?.asString == "ural_rule_missing_0" }.asJsonObject
        check(isolated.getAsJsonArray("process").size() == 1)
    }
}
