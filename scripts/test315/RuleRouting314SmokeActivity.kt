package com.v2ray.ang.handler

import android.os.Bundle
import android.util.Log
import androidx.activity.ComponentActivity
import androidx.lifecycle.lifecycleScope
import com.google.gson.JsonParser
import com.v2ray.ang.AppConfig
import com.v2ray.ang.core.CoreConfigManager
import com.v2ray.ang.core.CoreNativeManager
import com.v2ray.ang.core.LauncherManager
import com.v2ray.ang.dto.entities.ProfileItem
import com.v2ray.ang.dto.entities.RulesetItem
import com.v2ray.ang.enums.EConfigType
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import libv2ray.Libv2ray
import java.net.InetAddress
import java.net.ServerSocket
import java.net.SocketTimeoutException
import java.net.DatagramSocket
import java.net.DatagramPacket
import java.net.InetSocketAddress
import java.net.SocketException

/** Debug fixture: local SOCKS exits report their identity; no live VPN subscription is used. */
class RuleRouting314SmokeActivity : ComponentActivity() {
    private val servers = mutableListOf<ServerSocket>()
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        lifecycleScope.launch(Dispatchers.IO) {
            try {
                serve(19870, "MAIN")
                serve(19871, "RULE")
                CoreNativeManager.initCoreEnv(applicationContext)
                MmkvManager.encodeSettings(AppConfig.PREF_MODE, AppConfig.VPN)
                MmkvManager.encodeSettings(AppConfig.PREF_USE_HEV_TUNNEL, false)
                // Deliberately retain an old false setting: app rules must preserve the IP at runtime.
                MmkvManager.encodeSettings(AppConfig.PREF_ROUTE_ONLY_ENABLED, false)
                MmkvManager.encodeSettings(AppConfig.PREF_SIMULATE_BLOCK, false)
                MmkvManager.encodeSettings(AppConfig.PREF_URALVPN_DIRECT_DOMAINS, "")
                MmkvManager.encodeSettings(AppConfig.PREF_URALVPN_PROXY_DOMAINS, "")
                MmkvManager.encodeSettings(AppConfig.PREF_DELAY_TEST_URL, "http://203.0.113.10:18080/generate_204")
                for ((id, port) in listOf("314-main" to 19870, "314-rule" to 19871)) {
                    MmkvManager.encodeServerConfig(id, ProfileItem(configType = EConfigType.CUSTOM, remarks = id, subscriptionId = "314-fixture"))
                    MmkvManager.encodeServerRaw(id, raw(port))
                }
                MmkvManager.encodeServerConfig("314-standard", ProfileItem(configType = EConfigType.SOCKS, remarks = "314-standard", server = "127.0.0.1", serverPort = "19871"))
                MmkvManager.setSelectServer("314-main")
                val target = UralRuleLocations.encode(listOf("314-rule"))
                MmkvManager.encodeRoutingRulesets(mutableListOf(
                    UralRulePresets.lan().copy(enabled = false),
                    UralRulePresets.russia().copy(enabled = false),
                    // This broad rule previously swallowed app choices when ordered before them.
                    RulesetItem(id = "314-broad", remarks = "Fixture broad default", network = "tcp,udp", outboundTag = "proxy", enabled = true, locked = false),
                    RulesetItem(id = "314-app", remarks = "Fixture selected app", process = listOf("app.uralvpn.ruleprobe"), outboundTag = target, enabled = true, locked = false),
                    UralRulePresets.global(),
                ))
                val runtime = CoreConfigManager.getV2rayConfig(applicationContext, "314-main")
                check(runtime.status) { runtime.errorMessage.orEmpty() }
                Libv2ray.validateProfileConfig(runtime.content)
                val root = JsonParser.parseString(runtime.content).asJsonObject
                val appRule = root.getAsJsonObject("routing").getAsJsonArray("rules").first { it.asJsonObject.has("process") }.asJsonObject
                check(appRule.getAsJsonArray("process")[0].asString.toInt() == packageManager.getPackageUid("app.uralvpn.ruleprobe",0))
                check(appRule.get("outboundTag").asString.startsWith("ural_rule_"))
                for (id in listOf("314-main", "314-standard")) {
                    val probe = CoreConfigManager.getV2rayConfig4Speedtest(applicationContext, id)
                    check(probe.status) { "probe config $id: ${probe.errorMessage}" }
                    val json = JsonParser.parseString(probe.content).asJsonObject
                    check(json.getAsJsonObject("routing").getAsJsonArray("rules").none { it.asJsonObject.has("process") })
                    check(json.getAsJsonArray("outbounds").none { it.asJsonObject.get("tag")?.asString?.startsWith("ural_rule_") == true })
                    val ping = CoreNativeManager.measureOutboundDelay(probe.content, "http://203.0.113.10:18080/generate_204")
                    check(ping > 0) { "native ping failed for $id" }
                    Log.i("URAL314_SMOKE", "PING_PASS $id $ping")
                }
                withContext(Dispatchers.Main) { LauncherManager.startService(this@RuleRouting314SmokeActivity, "314-main") }
                Log.i("URAL314_SMOKE", "READY local exits; waiting for real VPN companion probes")
                delay(110000)
            } catch (e: Exception) {
                Log.e("URAL314_SMOKE", "FAIL ${e.javaClass.simpleName}: ${e.message}", e)
            } finally {
                withContext(Dispatchers.Main) { LauncherManager.stopService(this@RuleRouting314SmokeActivity); finish() }
                servers.forEach { it.close() }
            }
        }
    }

    private fun serve(port: Int, label: String) {
        val server = ServerSocket(port, 16, InetAddress.getByName("127.0.0.1"))
        server.soTimeout = 1000
        servers.add(server)
        lifecycleScope.launch(Dispatchers.IO) {
            while (isActive && !server.isClosed) {
                val socket = try { server.accept() } catch (_: SocketTimeoutException) { continue } catch (e:SocketException) { if(server.isClosed) break else throw e }
                launch(Dispatchers.IO) {
                    socket.use { s ->
                        try {
                            s.soTimeout = 10000
                            val input=s.getInputStream(); val output=s.getOutputStream()
                            check(input.read()==5)
                            val methods=input.read(); repeat(methods) { input.read() }
                            output.write(byteArrayOf(5,0)); output.flush()
                            check(input.read()==5); val command=input.read(); input.read()
                            when(input.read()) { 1 -> repeat(4){ input.read() }; 3 -> repeat(input.read()){ input.read() }; 4 -> repeat(16){ input.read() }; else -> error("SOCKS address") }
                            input.read(); input.read()
                            if (command == 3) {
                                val relay = DatagramSocket(InetSocketAddress("127.0.0.1", 0))
                                relay.soTimeout=1000
                                val relayPort=relay.localPort
                                output.write(byteArrayOf(5,0,0,1,127,0,0,1,(relayPort ushr 8).toByte(),relayPort.toByte()));output.flush()
                                val udpJob=lifecycleScope.launch(Dispatchers.IO) {
                                    try {
                                        while(isActive) {
                                            val bytes=ByteArray(4096);val packet=DatagramPacket(bytes,bytes.size)
                                            try { relay.receive(packet) } catch (_:SocketTimeoutException) { continue }
                                            val headerSize=when(bytes[3].toInt() and 255) {
                                                1 -> 10
                                                3 -> 7+(bytes[4].toInt() and 255)
                                                4 -> 22
                                                else -> error("SOCKS UDP address")
                                            }
                                            val response=bytes.copyOfRange(0,headerSize)+label.toByteArray()
                                            relay.send(DatagramPacket(response,response.size,packet.socketAddress))
                                            Log.i("URAL315_UDP_EXIT", label)
                                        }
                                    } catch (e:SocketException) { if(!relay.isClosed) throw e }
                                }
                                try { while(input.read()!=-1) {} } finally { udpJob.cancel();relay.close() }
                                return@use
                            }
                            check(command==1)
                            output.write(byteArrayOf(5,0,0,1,127,0,0,1,0,80));output.flush()
                            while (isActive) {
                                val request=StringBuilder()
                                while (!request.endsWith("\r\n\r\n") && request.length<16384) {
                                    val c=input.read(); if(c<0) return@use
                                    request.append(c.toChar())
                                }
                                val ping=request.startsWith("GET /generate_204 ")
                                val response=if(ping) "HTTP/1.1 204 No Content\r\nContent-Length: 0\r\nConnection: keep-alive\r\n\r\n"
                                    else "HTTP/1.1 200 OK\r\nContent-Length: ${label.length}\r\nConnection: keep-alive\r\n\r\n$label"
                                output.write(response.toByteArray()); output.flush()
                                Log.i("URAL314_EXIT", label)
                            }
                        } catch (e: Exception) { Log.d("URAL314_FIXTURE", "Connection ended: ${e.javaClass.simpleName}") }
                    }
                }
            }
        }
    }

    private fun raw(port:Int)="""{
      "log":{"loglevel":"debug"},
      "inbounds":[{"tag":"socks","listen":"127.0.0.1","port":10808,"protocol":"socks","settings":{"auth":"noauth","udp":true},"sniffing":{"enabled":true,"routeOnly":false,"destOverride":["http","tls"]}}],
      "outbounds":[{"tag":"proxy","protocol":"socks","settings":{"servers":[{"address":"127.0.0.1","port":$port}]}},{"tag":"direct","protocol":"freedom"},{"tag":"block","protocol":"blackhole"}],
      "routing":{"rules":[{"network":"tcp,udp","outboundTag":"proxy"}]}}
    """
}
