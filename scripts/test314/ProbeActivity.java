package com.uralvpn.fixture;

import android.app.Activity;
import android.os.Bundle;
import android.util.Log;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.DatagramSocket;
import java.net.DatagramPacket;
import java.io.ByteArrayOutputStream;

public final class ProbeActivity extends Activity {
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        final String expected = getIntent().getStringExtra("expected");
        final String kind = getIntent().getStringExtra("kind") == null ? "http" : getIntent().getStringExtra("kind");
        new Thread(() -> {
            HttpURLConnection connection = null;
            try {
                final String host = kind.startsWith("fake-") ? "who.routing315.test" : "203.0.113.10";
                InetAddress address = InetAddress.getByName(host);
                if (kind.startsWith("fake-")) {
                    String ip = address.getHostAddress();
                    if (!ip.startsWith("198.18.") && !ip.startsWith("198.19.")) throw new IllegalStateException("Expected FakeDNS answer, got "+ip);
                    Log.i("URAL314_PROBE", getPackageName()+" FAKE_DNS="+ip+" KIND="+kind);
                }
                if (kind.contains("udp")) {
                    try (DatagramSocket socket = new DatagramSocket()) {
                        socket.setSoTimeout(8000);
                        if (!kind.endsWith("unconnected")) socket.connect(new InetSocketAddress(address,18081));
                        byte[] payload = "route-check".getBytes("UTF-8");
                        socket.send(new DatagramPacket(payload,payload.length,address,18081));
                        byte[] bytes = new byte[128]; DatagramPacket reply=new DatagramPacket(bytes,bytes.length);
                        socket.receive(reply);
                        String actual=new String(reply.getData(),reply.getOffset(),reply.getLength(),"UTF-8");
                        if (!actual.equals(expected)) throw new IllegalStateException("expected="+expected+" actual="+actual);
                        Log.i("URAL314_PROBE", "PASS "+getPackageName()+" EXIT="+actual+" KIND="+kind);
                    }
                    return;
                }
                connection = (HttpURLConnection)new URL("http://"+host+":18080/who").openConnection();
                connection.setConnectTimeout(8000);
                connection.setReadTimeout(8000);
                ByteArrayOutputStream output = new ByteArrayOutputStream();
                byte[] buffer = new byte[128];
                int n;
                while ((n=connection.getInputStream().read(buffer))!=-1) output.write(buffer,0,n);
                String actual = output.toString("UTF-8");
                if (!actual.equals(expected)) throw new IllegalStateException("expected="+expected+" actual="+actual);
                Log.i("URAL314_PROBE", "PASS "+getPackageName()+" EXIT="+actual+" KIND="+kind);
            } catch(Exception e) { Log.e("URAL314_PROBE", "FAIL "+getPackageName()+" "+e, e); }
            finally { if(connection!=null)connection.disconnect(); runOnUiThread(this::finish); }
        }, "routing-fixture").start();
    }
}
