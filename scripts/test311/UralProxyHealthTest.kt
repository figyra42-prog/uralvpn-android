package com.v2ray.ang.handler

import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test

class UralProxyHealthTest {
    @Test fun staleAndOldNetworkSamplesAreIgnored() {
        assertNull(UralProxyHealth.parse("0,g,1,1,100", 31_000))
        val a = UralProxyHealth.Sample("a", 1, 1, 100, 100)
        assertNull(UralProxyHealth.delta(a, a.copy(generation = "b")))
        assertNull(UralProxyHealth.delta(a, a.copy(bytes = 0)))
    }
    @Test fun outboundBytesAloneAreNotSuccessEvidence() {
        assertFalse(UralProxyHealth.served(UralProxyHealth.Sample("a", 5, 0, 0, 100)))
        assertTrue(UralProxyHealth.served(UralProxyHealth.Sample("a", 1, 1, 100, 100)))
        assertTrue(UralProxyHealth.served(UralProxyHealth.Sample("a", 0, 0, 4096, 100)))
        assertFalse(UralProxyHealth.served(UralProxyHealth.Sample("a", 8, 1, 4096, 100)))
    }
}
