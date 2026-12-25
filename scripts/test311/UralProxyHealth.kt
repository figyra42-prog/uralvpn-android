package com.v2ray.ang.handler

import android.os.SystemClock

/** Snapshots are published by the daemon; task services never read its native instance. */
object UralProxyHealth {
    private const val KEY = "ural_proxy_health311"
    data class Sample(val generation: String, val tried: Long, val answered: Long, val bytes: Long, val at: Long)
    fun publish(raw: String) {
        if (raw.isNotBlank()) MmkvManager.encodeSettings(KEY, "${SystemClock.elapsedRealtime()},$raw")
    }
    fun read(): Sample? = parse(MmkvManager.decodeSettingsString(KEY).orEmpty(), SystemClock.elapsedRealtime())
    internal fun parse(raw: String, now: Long): Sample? = runCatching {
        val p = raw.split(',')
        require(p.size == 5)
        val at = p[0].toLong()
        require(now >= at && now - at <= 30_000L)
        Sample(p[1], p[2].toLong(), p[3].toLong(), p[4].toLong(), at)
    }.getOrNull()
    internal fun delta(before: Sample?, now: Sample?): Sample? {
        if (before == null || now == null || before.generation != now.generation || now.at < before.at) return null
        val t = now.tried - before.tried
        val a = now.answered - before.answered
        val b = now.bytes - before.bytes
        if (t < 0 || a < 0 || b < 0) return null
        return Sample(now.generation, t, a, b, now.at)
    }
    internal fun served(delta: Sample?): Boolean {
        delta ?: return false
        // A returned payload proves the proxy carries responses. A high failure
        // ratio still requires a probe even if another request succeeded.
        if (delta.tried >= 4 && delta.answered * 2 <= delta.tried) return false
        return delta.answered > 0 || delta.bytes >= 1024
    }
}
