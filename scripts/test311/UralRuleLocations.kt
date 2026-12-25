package com.v2ray.ang.handler

import android.content.Context
import com.google.gson.JsonArray
import com.google.gson.JsonElement
import com.google.gson.JsonObject
import com.v2ray.ang.core.CoreConfigManager

/** Local rule targets use profile IDs, never mutable display names. */
object UralRuleLocations {
    const val PREFIX = "ural-location:"
    fun ids(target: String): List<String> = if (target.startsWith(PREFIX))
        target.removePrefix(PREFIX).split(',').filter { it.isNotBlank() }.distinct().take(3) else emptyList()
    fun encode(ids: List<String>): String = PREFIX + ids.filter { it.isNotBlank() }.distinct().take(3).joinToString(",")
    fun label(target: String): String = ids(target).joinToString(" → ") {
        MmkvManager.decodeServerConfig(it)?.remarks ?: "Удалённая локация"
    }

    fun apply(root: JsonObject, context: Context) {
        val targets = MmkvManager.decodeRoutingRulesets().orEmpty()
            .filter { it.enabled && it.outboundTag.startsWith(PREFIX) }.map { it.outboundTag }.distinct()
        applyTargets(root, targets) { guid -> CoreConfigManager.ruleLocationConfig(context, guid) }
    }

    internal fun applyTargets(root: JsonObject, targets: List<String>, build: (String) -> JsonObject) {
        if (targets.isEmpty()) return
        val routing = root.getAsJsonObject("routing") ?: return
        val rules = routing.getAsJsonArray("rules") ?: return
        val outbounds = root.getAsJsonArray("outbounds") ?: error("Missing outbounds")
        val balancers = routing.getAsJsonArray("balancers") ?: JsonArray().also { routing.add("balancers", it) }
        val used = outbounds.mapNotNull { it.asJsonObject.get("tag")?.asString }.toMutableSet()
        val probes = mutableListOf<String>()
        for ((group, target) in targets.withIndex()) {
            val matched = rules.filter { it.isJsonObject && it.asJsonObject.get("outboundTag")?.takeIf { tag -> tag.isJsonPrimitive }?.asString == target }
            if (matched.isEmpty()) continue
            val ids = ids(target)
            require(ids.isNotEmpty()) { "Не выбрана локация для правила" }
            val members = ids.mapIndexed { rank, guid ->
                val config = build(guid)
                val prefix = "ural_rule_${group.toString().padStart(3, '0')}_"
                val entry = prefix + rank.toString().padStart(3, '0')
                importOutbounds(config, entry).forEach { ob ->
                    require(used.add(ob.get("tag").asString)) { "Duplicate rule location tag" }
                    outbounds.add(ob)
                }
                config.getAsJsonObject("dns")?.getAsJsonObject("hosts")?.let { hosts ->
                    val dns = root.getAsJsonObject("dns") ?: JsonObject().also { root.add("dns", it) }
                    val dest = dns.getAsJsonObject("hosts") ?: JsonObject().also { dns.add("hosts", it) }
                    hosts.entrySet().forEach { (key, value) -> if (!dest.has(key)) dest.add(key, value.deepCopy()) }
                }
                entry
            }
            for (element in matched) {
                val rule = element.asJsonObject
                if (members.size == 1) rule.addProperty("outboundTag", members.first()) else {
                    rule.remove("outboundTag")
                    rule.addProperty("balancerTag", "ural_locations_$group")
                }
            }
            if (members.size > 1) {
                probes.addAll(members)
                balancers.add(JsonObject().apply {
                    addProperty("tag", "ural_locations_$group")
                    add("selector", JsonArray().apply { members.forEach { add(it) } })
                    addProperty("fallbackTag", members.first())
                    add("strategy", JsonObject().apply { addProperty("type", "leastPing") })
                })
            }
        }
        if (probes.isNotEmpty()) {
            // A core exposes one observatory feature. Extend the existing kind,
            // preserving the panel's probe settings and selectors.
            val keys = listOf("observatory", "burstObservatory").filter { root.get(it)?.isJsonObject == true }.ifEmpty { listOf("observatory") }
            for (key in keys) {
                val obs = root.getAsJsonObject(key) ?: JsonObject().also {
                    it.addProperty("probeUrl", "https://www.gstatic.com/generate_204")
                    it.addProperty("probeInterval", "30s")
                    it.addProperty("enableConcurrency", true)
                    root.add(key, it)
                }
                val selectors = obs.getAsJsonArray("subjectSelector") ?: JsonArray().also { obs.add("subjectSelector", it) }
                probes.forEach { tag -> if (selectors.none { it.asString == tag }) selectors.add(tag) }
            }
        }
    }

    /** Import only the selected outbound and its chain dependencies. */
    internal fun importOutbounds(config: JsonObject, entry: String): List<JsonObject> {
        val all = config.getAsJsonArray("outbounds")?.map { it.asJsonObject } ?: error("Location has no outbounds")
        val indexed = all.associateBy { it.get("tag")?.asString ?: error("Untagged location outbound") }
        val primary = indexed["proxy"] ?: all.singleOrNull {
            it.get("protocol")?.asString !in setOf("freedom", "blackhole", "dns", "loopback")
        } ?: error("Выберите отдельную локацию, а не JSON-автопилот")
        require(primary.get("protocol")?.asString !in setOf("freedom", "blackhole", "dns", "loopback")) { "Локация должна быть прокси" }
        val names = linkedMapOf(primary.get("tag").asString to entry)
        val visiting = mutableSetOf<String>()
        val done = mutableSetOf<String>()
        val output = mutableListOf<JsonObject>()
        fun dependencies(ob: JsonObject): List<String> = listOfNotNull(
            ob.getAsJsonObject("streamSettings")?.getAsJsonObject("sockopt")?.get("dialerProxy")?.asString,
            ob.getAsJsonObject("proxySettings")?.get("tag")?.asString,
        ).filter { it.isNotBlank() }
        fun visit(tag: String) {
            if (tag in done) return
            require(visiting.add(tag)) { "Цикл в цепочке локации" }
            val original = indexed[tag] ?: error("Missing location dependency: $tag")
            val clone = original.deepCopy()
            for (dep in dependencies(original)) {
                names.getOrPut(dep) { "ural_dep_${entry}_${names.size}" }
                visit(dep)
            }
            clone.addProperty("tag", names.getValue(tag))
            clone.getAsJsonObject("streamSettings")?.getAsJsonObject("sockopt")?.let { sock ->
                sock.get("dialerProxy")?.asString?.takeIf { it.isNotBlank() }?.let { sock.addProperty("dialerProxy", names.getValue(it)) }
            }
            clone.getAsJsonObject("proxySettings")?.let { ps ->
                ps.get("tag")?.asString?.takeIf { it.isNotBlank() }?.let { ps.addProperty("tag", names.getValue(it)) }
            }
            output.add(clone)
            visiting.remove(tag)
            done.add(tag)
        }
        visit(primary.get("tag").asString)
        return output
    }
}
