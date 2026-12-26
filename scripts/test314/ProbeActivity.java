package com.uralvpn.fixture;

import android.app.Activity;
import android.os.Bundle;
import android.util.Log;
import java.net.HttpURLConnection;
import java.net.URL;
import java.io.ByteArrayOutputStream;

public final class ProbeActivity extends Activity {
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        final String expected = getIntent().getStringExtra("expected");
        new Thread(() -> {
            HttpURLConnection connection = null;
            try {
                connection = (HttpURLConnection)new URL("http://203.0.113.10:18080/who").openConnection();
                connection.setConnectTimeout(8000);
                connection.setReadTimeout(8000);
                ByteArrayOutputStream output = new ByteArrayOutputStream();
                byte[] buffer = new byte[128];
                int n;
                while ((n=connection.getInputStream().read(buffer))!=-1) output.write(buffer,0,n);
                String actual = output.toString("UTF-8");
                if (!actual.equals(expected)) throw new IllegalStateException("expected="+expected+" actual="+actual);
                Log.i("URAL314_PROBE", "PASS "+getPackageName()+" EXIT="+actual);
            } catch(Exception e) { Log.e("URAL314_PROBE", "FAIL "+getPackageName()+" "+e, e); }
            finally { if(connection!=null)connection.disconnect(); runOnUiThread(this::finish); }
        }, "routing-fixture").start();
    }
}
