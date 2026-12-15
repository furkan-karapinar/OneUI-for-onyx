import android.content.Context;
import android.os.IBinder;
import android.os.Looper;
import java.lang.reflect.Method;

/** Foreground diagnostic host for the original Infinity X implementation. */
public final class QesdBridge {
    public static void main(String[] args) {
        try {
            start(args);
        } catch (Throwable e) {
            e.printStackTrace();
            System.exit(1);
        }
    }
    private static void start(String[] args) throws Exception {
        if (android.os.Process.myUid() != 1000) {
            throw new SecurityException("Run as system UID");
        }
        Looper.prepareMainLooper();
        Class<?> thread = Class.forName("android.app.ActivityThread");
        Object instance = thread.getMethod("systemMain").invoke(null);
        Context context = (Context) thread.getMethod("getSystemContext").invoke(instance);
        Class<?> impl = Class.forName("vendor.qti.frameworks.utils.QesdkSysServiceImpl");
        var constructor = impl.getDeclaredConstructor(Context.class);
        constructor.setAccessible(true);
        IBinder binder = (IBinder) constructor.newInstance(context);
        System.out.println("implementation constructed");
        if (args.length != 1 || !args[0].equals("--publish")) {
            System.exit(0);
        }
        Class<?> manager = Class.forName("android.os.ServiceManager");
        Method check = manager.getMethod("checkService", String.class);
        String name = "vendor.qti.qesdsys.IQesdSys/default";
        if (check.invoke(null, name) != null) {
            throw new IllegalStateException("Service already registered");
        }
        manager.getMethod("addService", String.class, IBinder.class)
            .invoke(null, name, binder);
        if (check.invoke(null, name) == null) {
            throw new IllegalStateException("Registration failed");
        }
        System.out.println("service registered");
        Looper.loop();
    }
}
