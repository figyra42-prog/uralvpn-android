package com.v2ray.ang.handler

import com.v2ray.ang.dto.entities.ProfileItem
import com.v2ray.ang.enums.EConfigType
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test

class UralRuleLocationRebindTest {
    private fun profile(name: String, host: String = "one.example", sub: String = "sub") =
        ProfileItem(configType = EConfigType.VLESS, subscriptionId = sub, remarks = name,
            server = host, serverPort = "443", password = "test-user")

    @Test fun replacementSurvivesFreshGuidsAndMetadataChanges() {
        val old = profile("Finland")
        val next = old.copy(addedTime = 3, description = "new text", serverDescription = "new label")
        assertEquals("new-guid", UralRuleLocationRebind.replacement(old, null, mapOf("new-guid" to next), emptyMap(), "sub"))
    }
    @Test fun uniqueSubscriptionLocationCanRotateItsEndpoint() {
        assertEquals("new", UralRuleLocationRebind.replacement(profile("Finland"), null,
            mapOf("new" to profile("Finland", "rotated.example")), emptyMap(), "sub"))
    }
    @Test fun duplicateNamesNeedAnUnambiguousConnectionIdentity() {
        val choices = mapOf("correct" to profile("Same"), "other" to profile("Same", "two.example"))
        assertEquals("correct", UralRuleLocationRebind.replacement(profile("Same"), null, choices, emptyMap(), "sub"))
        assertNull(UralRuleLocationRebind.replacement(profile("Same", "removed.example"), null, choices, emptyMap(), "sub"))
    }
    @Test fun neverFallsBackToAnotherSubscriptionOrFirstProfile() {
        assertNull(UralRuleLocationRebind.replacement(profile("Finland"), null,
            mapOf("foreign" to profile("Finland", sub = "other"), "unrelated" to profile("Germany", "different.example")), emptyMap(), "sub"))
        assertNull(UralRuleLocationRebind.replacement(profile("Finland").copy(manual = true), null,
            mapOf("next" to profile("Finland")), emptyMap(), "sub"))
    }
    @Test fun customLocationsUseOutboundIdentityAndUniqueScopedNames() {
        val old = ProfileItem(configType = EConfigType.CUSTOM, subscriptionId = "sub", remarks = "Finland")
        val raw = """{"outbounds":[{"tag":"proxy","protocol":"socks","settings":{"servers":[{"address":"127.0.0.1","port":1234}]}}]}"""
        assertEquals("next", UralRuleLocationRebind.replacement(old, raw,
            mapOf("next" to old.copy(remarks = "Renamed")), mapOf("next" to raw), "sub"))
        assertNull(UralRuleLocationRebind.replacement(old, null,
            mapOf("a" to old, "b" to old.copy()), emptyMap(), "sub"))
    }
}
