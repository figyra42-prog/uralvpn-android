package com.v2ray.ang.core

import com.google.gson.JsonParser
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test

class UralAppRoutingTest {
    @Test fun resolvesPackagesBeforeBroadRulesAndPreservesOriginalDestination() {
        val root = JsonParser.parseString("""{"inbounds":[{"tag":"tun","sniffing":{"enabled":true,"routeOnly":false}}],"routing":{"rules":[{"network":"tcp,udp","outboundTag":"proxy"},{"process":["test.app"],"outboundTag":"rule-location"},{"port":"53","outboundTag":"dns-out"}]}}""").asJsonObject
        UralAppRouting.prepare(root) { names -> assertEquals(listOf("test.app"), names); listOf("10123") }
        val rules = root.getAsJsonObject("routing").getAsJsonArray("rules")
        assertEquals("dns-out", rules[0].asJsonObject["outboundTag"].asString)
        assertEquals("rule-location", rules[1].asJsonObject["outboundTag"].asString)
        assertEquals("10123", rules[1].asJsonObject.getAsJsonArray("process")[0].asString)
        assertTrue(root.getAsJsonArray("inbounds")[0].asJsonObject.getAsJsonObject("sniffing")["routeOnly"].asBoolean)
    }
    @Test fun doesNotWidenAnUninstalledAppRule() {
        val root = JsonParser.parseString("""{"routing":{"rules":[{"process":["missing.app"],"outboundTag":"rule-location"}]}}""").asJsonObject
        assertThrows(IllegalArgumentException::class.java) { UralAppRouting.prepare(root) { emptyList() } }
    }
    @Test fun keepsResolvedUidsAndRuleOrderWithinApps() {
        val root = JsonParser.parseString("""{"routing":{"rules":[{"process":["10123"],"outboundTag":"first"},{"process":["10124"],"outboundTag":"second"}]}}""").asJsonObject
        UralAppRouting.prepare(root) { assertTrue(it.isEmpty()); emptyList() }
        assertEquals("first",root.getAsJsonObject("routing").getAsJsonArray("rules")[0].asJsonObject["outboundTag"].asString)
    }
    @Test fun profilesWithoutAppRulesAreUnchanged() {
        val root = JsonParser.parseString("""{"routing":{"rules":[{"outboundTag":"proxy"}]}}""").asJsonObject
        val before = root.toString()
        UralAppRouting.prepare(root) { error("Unexpected resolver") }
        assertEquals(before, root.toString())
    }
}
