package com.v2ray.ang.handler

import com.google.gson.JsonParser
import com.v2ray.ang.dto.entities.ProfileItem
import com.v2ray.ang.enums.EConfigType
import java.util.Locale

/** Subscription replacement identity; an ambiguous location never picks an arbitrary server. */
internal object UralRuleLocationRebind {
    fun replacement(
        old: ProfileItem, oldRaw: String?,
        profiles: Map<String, ProfileItem>, rawConfigs: Map<String, String>, subscriptionId: String,
    ): String? {
        if (old.subscriptionId != subscriptionId || old.manual) return null
        val candidates = profiles.filterValues {
            it.subscriptionId == subscriptionId && it.configType == old.configType && !it.manual
        }
        val identity = candidates.filter { (id, profile) ->
            if (old.configType == EConfigType.CUSTOM) {
                val before = outbounds(oldRaw)
                before != null && before == outbounds(rawConfigs[id])
            } else old.duplicateIdentity().copy(serverDescription = null) ==
                profile.duplicateIdentity().copy(serverDescription = null)
        }
        val name = old.remarks.trim().lowercase(Locale.ROOT)
        val sameName: (ProfileItem) -> Boolean = {
            name.isNotEmpty() && it.remarks.trim().lowercase(Locale.ROOT) == name
        }
        identity.filterValues(sameName).keys.singleOrNull()?.let { return it }
        identity.keys.singleOrNull()?.let { return it }
        return candidates.filterValues(sameName).keys.singleOrNull()
    }

    private fun outbounds(raw: String?) = raw?.let {
        runCatching { JsonParser.parseString(it).asJsonObject.getAsJsonArray("outbounds") }.getOrNull()
    }
}
