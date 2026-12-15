package org.xmos.dt2w;
import android.content.*;
public class Boot extends BroadcastReceiver {
    @Override public void onReceive(Context c, Intent i) {
        c.startForegroundService(new Intent(c, Dt2wService.class));
    }
}
