package com.v2ray.ang.ui.routing

/** Deterministic eligibility shared by editor validation and its visible explanation. */
internal object UralRuleEditorPolicy {
    enum class Blocker { ANDROID_VERSION, VPN_MODE, HEV_TUN, ROUTE_ONLY }

    fun blocker(sdk: Int, vpnMode: Boolean, hevTun: Boolean, routeOnly: Boolean): Blocker? = when {
        sdk < 29 -> Blocker.ANDROID_VERSION
        !vpnMode -> Blocker.VPN_MODE
        hevTun -> Blocker.HEV_TUN
        !routeOnly -> Blocker.ROUTE_ONLY
        else -> null
    }

    fun entries(text: String): List<String> = text.split('\n', '\r', ',', ' ', '\t')
        .map(String::trim).filter(String::isNotEmpty).distinct()
}

internal data class UralRuleEditorState(
    val loading: Boolean = true,
    val locations: List<Pair<String, String>> = emptyList(),
    val routeOnly: Boolean = false,
    val blocker: UralRuleEditorPolicy.Blocker? = null,
    val failed: Boolean = false,
)
