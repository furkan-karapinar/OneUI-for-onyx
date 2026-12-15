package org.xmos.dt2w;
import android.app.*;
import android.content.*;
import android.hardware.*;
import android.os.*;
import android.provider.Settings;
import java.io.FileWriter;

// Samsung SystemUI never listens to the onyx double-tap sensor and never
// enables the touch gesture. Enable it, listen, wake the screen.
public class Dt2wService extends Service {
    private static final String NODE = "/sys/class/touch/touch_dev/gesture_double_tap_enabled";
    private SensorManager sm;
    private Sensor tap;
    private PowerManager pm;
    private final TriggerEventListener trig = new TriggerEventListener() {
        @Override public void onTrigger(TriggerEvent e) { onTap(); arm(); }
    };
    private final SensorEventListener cont = new SensorEventListener() {
        @Override public void onSensorChanged(SensorEvent e) { onTap(); }
        @Override public void onAccuracyChanged(Sensor s, int a) {}
    };

    private boolean enabled() {
        return Settings.System.getInt(getContentResolver(), "double_tab_to_wake_up", 1) != 0;
    }

    private void writeNode(boolean on) {
        try (FileWriter w = new FileWriter(NODE)) { w.write(on ? "1" : "0"); } catch (Exception ignored) {}
    }

    @SuppressWarnings("deprecation")
    private void onTap() {
        if (!enabled() || pm.isInteractive()) return;
        PowerManager.WakeLock wl = pm.newWakeLock(PowerManager.SCREEN_BRIGHT_WAKE_LOCK
                | PowerManager.ACQUIRE_CAUSES_WAKEUP, "xmos:dt2w");
        wl.acquire(1000);
    }

    private void arm() {
        if (tap == null) return;
        if (tap.getReportingMode() == Sensor.REPORTING_MODE_ONE_SHOT) sm.requestTriggerSensor(trig, tap);
        else sm.registerListener(cont, tap, SensorManager.SENSOR_DELAY_NORMAL);
    }

    @Override public void onCreate() {
        super.onCreate();
        NotificationManager nm = getSystemService(NotificationManager.class);
        nm.createNotificationChannel(new NotificationChannel("dt2w", "DT2W", NotificationManager.IMPORTANCE_MIN));
        startForeground(1, new Notification.Builder(this, "dt2w").setSmallIcon(android.R.drawable.ic_lock_idle_lock)
                .setContentTitle("Çift dokunarak uyandır").build());
        pm = getSystemService(PowerManager.class);
        sm = getSystemService(SensorManager.class);
        for (Sensor s : sm.getSensorList(Sensor.TYPE_ALL))
            if ("org.lineageos.sensor.double_tap".equals(s.getStringType())) { tap = s; break; }
        writeNode(enabled());
        getContentResolver().registerContentObserver(Settings.System.getUriFor("double_tab_to_wake_up"), false,
                new android.database.ContentObserver(new Handler(Looper.getMainLooper())) {
                    @Override public void onChange(boolean self) { writeNode(enabled()); }
                });
        arm();
    }

    @Override public int onStartCommand(Intent i, int f, int id) { return START_STICKY; }
    @Override public IBinder onBind(Intent i) { return null; }
}
