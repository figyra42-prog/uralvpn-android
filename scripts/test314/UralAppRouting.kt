package com.v2ray.ang.core

import com.google.gson.JsonArray
import com.google.gson.JsonObject

/** Runtime-only app routing. Persisted package names and the user's DNS choice stay intact. */
internal object UralAppRouting {
    fun prepare(root: JsonObject, resolve: (List<String>) -> List<String>) {
        val rules = root.getAsJsonObject("routing")?.getAsJsonArray("rules") ?: return
        val apps = rules.filter { it.isJsonObject && it.asJsonObject.getAsJsonArray("process")?.size()?.let { n -> n > 0 } == true }
        if (apps.isEmpty()) return
        for (element in apps) {
            val rule = element.asJsonObject
            val names = rule.getAsJsonArray("process").map { it.asString }
            val numeric = names.filter { it.toIntOrNull() != null }
            val packages = names.filter { it.toIntOrNull() == null }
            val uids = (numeric + resolve(packages)).distinct()
            require(uids.isNotEmpty()) { "No installed UID for application routing rule" }
            rule.add("process", JsonArray().apply { uids.forEach { add(it) } })
        }
        // Android's getConnectionOwnerUid needs the original destination IP. Domain
        // sniffing must only affect routing while an app rule is active.
        root.getAsJsonArray("inbounds")?.forEach { element ->
            val inbound = element.asJsonObject
            val sniffing = inbound.getAsJsonObject("sniffing") ?: return@forEach
            sniffing.addProperty("routeOnly", true)
        }
        // App choices apply to all of the app's sites, including domains present in
        // broad Russia/direct or catch-all rules. Explicit DNS hijacks still run first.
        val dns = rules.filter { element ->
            val r = element.asJsonObject
            r.get("port")?.asString == "53" || r.get("outboundTag")?.asString == "dns-out"
        }
        val ordered = JsonArray()
        dns.forEach { ordered.add(it) }
        apps.filter { it !in dns }.forEach { ordered.add(it) }
        rules.filter { it !in dns && it !in apps }.forEach { ordered.add(it) }
        root.getAsJsonObject("routing").add("rules", ordered)
    }
}
