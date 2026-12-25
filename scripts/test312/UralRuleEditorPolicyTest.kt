package com.v2ray.ang.ui.routing

import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test

class UralRuleEditorPolicyTest {
    @Test fun routeOnlyExplainsTheReportedSaveFailure() {
        assertEquals(UralRuleEditorPolicy.Blocker.ROUTE_ONLY,
            UralRuleEditorPolicy.blocker(37, true, false, false))
        assertNull(UralRuleEditorPolicy.blocker(37, true, false, true))
    }
    @Test fun unsupportedModesHaveTheirOwnExplanation() {
        assertEquals(UralRuleEditorPolicy.Blocker.ANDROID_VERSION,
            UralRuleEditorPolicy.blocker(28, true, false, true))
        assertEquals(UralRuleEditorPolicy.Blocker.VPN_MODE,
            UralRuleEditorPolicy.blocker(37, false, false, true))
        assertEquals(UralRuleEditorPolicy.Blocker.HEV_TUN,
            UralRuleEditorPolicy.blocker(37, true, true, true))
    }
    @Test fun androidTenBoundaryIsSupported() {
        assertNull(UralRuleEditorPolicy.blocker(29, true, false, true))
    }
    @Test fun pickerValuesRemainExactPackageIdsAndKeepOrder() {
        assertEquals(listOf("org.telegram.messenger", "com.android.chrome"),
            UralRuleEditorPolicy.entries("org.telegram.messenger\ncom.android.chrome\norg.telegram.messenger"))
    }
    @Test fun emptyAndLegacySeparatedInputsAreHandled() {
        assertTrue(UralRuleEditorPolicy.entries(" \n\r\t,").isEmpty())
        assertEquals(listOf("a.b", "c.d", "e.f"), UralRuleEditorPolicy.entries(" a.b, c.d\r\ne.f\t"))
    }
}
