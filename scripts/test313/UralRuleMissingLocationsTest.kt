package com.v2ray.ang.handler

import com.google.gson.JsonParser
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test

class UralRuleMissingLocationsTest {
    private fun root(target: String) = JsonParser.parseString("""{
      "outbounds":[{"tag":"proxy","protocol":"socks"}],
      "routing":{"rules":[{"process":["10042"],"outboundTag":"$target"},{"outboundTag":"proxy"}]}}
    """).asJsonObject
    private fun location() = JsonParser.parseString("""{"outbounds":[{"tag":"proxy","protocol":"socks"}]}""").asJsonObject

    @Test fun missingPrimaryKeepsTheOrderedReserveAndDefaultVpnRoute() {
        val target = UralRuleLocations.encode(listOf("removed", "reserve"))
        val root = root(target)
        UralRuleLocations.applyTargets(root, listOf(target)) { if (it == "reserve") location() else null }
        val rules = root.getAsJsonObject("routing").getAsJsonArray("rules")
        assertEquals("ural_rule_000_001", rules[0].asJsonObject.get("outboundTag").asString)
        assertEquals("proxy", rules[1].asJsonObject.get("outboundTag").asString)
        assertFalse(root.has("observatory"))
    }
    @Test fun allMissingBlocksOnlyMatchingTrafficAndLeavesVpnConfigurationBuildable() {
        val target = UralRuleLocations.encode(listOf("missing-a", "missing-b"))
        val root = root(target)
        UralRuleLocations.applyTargets(root, listOf(target)) { null }
        val rules = root.getAsJsonObject("routing").getAsJsonArray("rules")
        val isolated = rules[0].asJsonObject
        assertEquals("ural_rule_missing_0", isolated.get("outboundTag").asString)
        assertEquals("10042", isolated.getAsJsonArray("process")[0].asString)
        assertEquals("proxy", rules[1].asJsonObject.get("outboundTag").asString)
        val blocked = root.getAsJsonArray("outbounds").last().asJsonObject
        assertEquals("blackhole", blocked.get("protocol").asString)
        assertFalse(root.has("observatory"))
    }
    @Test fun aliasChainsResolveAndCyclesAreRejected() {
        assertEquals("latest", UralRuleLocations.resolveAlias("original", mapOf("original" to "next", "next" to "latest")))
        assertEquals("existing", UralRuleLocations.resolveAlias("existing", emptyMap()))
        assertNull(UralRuleLocations.resolveAlias("a", mapOf("a" to "b", "b" to "a")))
    }
}
