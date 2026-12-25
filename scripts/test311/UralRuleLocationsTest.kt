package com.v2ray.ang.handler

import com.google.gson.JsonParser
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test

class UralRuleLocationsTest {
    @Test fun appliesOrderedReservesWithoutChangingMainProxyOrPanelObservers() {
        val target = UralRuleLocations.encode(listOf("one", "two"))
        val root = JsonParser.parseString("""{"outbounds":[{"tag":"proxy","protocol":"vless"}],"routing":{"rules":[{"domain":["example.org"],"outboundTag":"$target"},{"outboundTag":"proxy"}]},"burstObservatory":{"subjectSelector":["proxy"],"pingConfig":{"interval":"60s"}}}""").asJsonObject
        UralRuleLocations.applyTargets(root, listOf(target)) { JsonParser.parseString("""{"outbounds":[{"tag":"proxy","protocol":"vless"}]}""").asJsonObject }
        assertEquals(3, root.getAsJsonArray("outbounds").size())
        val routing = root.getAsJsonObject("routing")
        assertEquals("proxy", routing.getAsJsonArray("rules")[1].asJsonObject.get("outboundTag").asString)
        assertFalse(routing.getAsJsonArray("rules")[0].asJsonObject.has("outboundTag"))
        val group = routing.getAsJsonArray("balancers")[0].asJsonObject
        assertEquals("ural_rule_000_000", group.get("fallbackTag").asString)
        assertEquals("60s", root.getAsJsonObject("burstObservatory").getAsJsonObject("pingConfig").get("interval").asString)
        assertEquals(3, root.getAsJsonObject("burstObservatory").getAsJsonArray("subjectSelector").size())
        assertFalse(root.has("observatory"))
    }
    @Test fun targetIdsKeepOrderAndRemoveDuplicates() {
        assertEquals(listOf("a", "b"), UralRuleLocations.ids(UralRuleLocations.encode(listOf("a", "b", "a", ""))))
    }
    @Test fun chainTagsAreIsolatedAndUnusedOutboundsAreNotImported() {
        val source = JsonParser.parseString("""{"outbounds":[
          {"tag":"proxy","protocol":"vless","streamSettings":{"sockopt":{"dialerProxy":"next"}}},
          {"tag":"next","protocol":"socks"},{"tag":"unused","protocol":"vless"}]}""").asJsonObject
        val result = UralRuleLocations.importOutbounds(source, "ural_rule_000_000")
        assertEquals(2, result.size)
        val primary = result.first { it.get("tag").asString == "ural_rule_000_000" }
        val via = primary.getAsJsonObject("streamSettings").getAsJsonObject("sockopt").get("dialerProxy").asString
        assertTrue(result.any { it.get("tag").asString == via })
        assertEquals("proxy", source.getAsJsonArray("outbounds")[0].asJsonObject.get("tag").asString)
    }
    @Test fun cyclicOrMissingChainFailsInsteadOfUsingDefaultProxy() {
        for (next in listOf("proxy", "missing")) {
            val source = JsonParser.parseString("""{"outbounds":[{"tag":"proxy","protocol":"vless","streamSettings":{"sockopt":{"dialerProxy":"$next"}}}]}""").asJsonObject
            assertThrows(RuntimeException::class.java) { UralRuleLocations.importOutbounds(source, "ural_rule_000_000") }
        }
    }
    @Test fun directLocationIsRejected() {
        val source = JsonParser.parseString("""{"outbounds":[{"tag":"proxy","protocol":"freedom"}]}""").asJsonObject
        assertThrows(RuntimeException::class.java) { UralRuleLocations.importOutbounds(source, "ural_rule_000_000") }
    }
}
