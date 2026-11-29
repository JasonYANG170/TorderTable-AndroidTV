package cn.r10d.tabletpad;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.res.Configuration;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.Insets;
import android.graphics.PixelFormat;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.hardware.input.InputManager;
import android.os.IBinder;
import android.os.RemoteException;
import android.os.SystemClock;
import android.util.Log;
import android.view.Gravity;
import android.view.InputDevice;
import android.view.KeyCharacterMap;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewConfiguration;
import android.view.WindowInsets;
import android.view.WindowManager;
import android.view.WindowManagerGlobal;
import android.view.WindowMetrics;
import android.widget.LinearLayout;
import android.widget.TextView;

public final class PadService extends Service {
    private static final String CHANNEL = "tablet_remote";
    private static final int BUTTON_DP = 54;
    private static final int BUTTON_MARGIN_DP = 3;
    private static final int PANEL_COLOR = 0xf21a202b;
    private static final int BUTTON_COLOR = 0xff303b4c;
    private static final int SELECT_COLOR = 0xffa7c8ff;

    private WindowManager windows;
    private LinearLayout panel;
    private InputManager input;
    private WindowManager.LayoutParams window;
    private SharedPreferences position;
    private boolean expanded = true;

    @Override
    public void onCreate() {
        super.onCreate();
        windows = getSystemService(WindowManager.class);
        input = getSystemService(InputManager.class);
        position = getSharedPreferences("remote_position", MODE_PRIVATE);
        getSystemService(NotificationManager.class).createNotificationChannel(
                new NotificationChannel(CHANNEL, getText(R.string.app_name),
                    NotificationManager.IMPORTANCE_LOW));
        PendingIntent showPad = PendingIntent.getActivity(this, 0,
                new Intent(this, ShowPadActivity.class), PendingIntent.FLAG_IMMUTABLE);
        startForeground(1, new Notification.Builder(this, CHANNEL)
                .setContentTitle(getText(R.string.app_name))
                .setSmallIcon(android.R.drawable.ic_menu_directions)
                .setContentIntent(showPad)
                .setOngoing(true)
                .build());

        panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setPadding(dp(5), dp(5), dp(5), dp(5));
        panel.setBackground(rounded(PANEL_COLOR, 16));

        window = new WindowManager.LayoutParams(
                WindowManager.LayoutParams.WRAP_CONTENT, WindowManager.LayoutParams.WRAP_CONTENT,
                WindowManager.LayoutParams.TYPE_SYSTEM_DIALOG,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE
                        | WindowManager.LayoutParams.FLAG_ALT_FOCUSABLE_IM
                        | WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL,
                PixelFormat.TRANSLUCENT);
        window.gravity = Gravity.BOTTOM | Gravity.RIGHT;
        window.x = dp(position.getInt("right_dp", 16));
        window.y = dp(position.getInt("bottom_dp", 16));
        window.setFitInsetsTypes(WindowInsets.Type.systemBars() | WindowInsets.Type.ime());
        window.softInputMode = WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE;
        window.setTitle("R10D Tablet Remote");
        render();
        windows.addView(panel, window);
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        return START_STICKY;
    }

    @Override
    public void onDestroy() {
        if (panel != null && panel.isAttachedToWindow()) {
            windows.removeViewImmediate(panel);
        }
        super.onDestroy();
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    @Override
    public void onConfigurationChanged(Configuration configuration) {
        super.onConfigurationChanged(configuration);
        render();
    }

    private void render() {
        panel.removeAllViews();
        if (!expanded) {
            TextView toggle = addButton(row(), getText(R.string.open_pad), R.string.app_name,
                    78, false, this::toggle);
            makeDraggable(toggle);
            return;
        }

        LinearLayout top = row();
        TextView handle = addButton(top, "⠿", R.string.drag, BUTTON_DP, false, null);
        makeDraggable(handle);
        addKey(top, "▲", R.string.up, KeyEvent.KEYCODE_DPAD_UP);
        addButton(top, "−", R.string.collapse, BUTTON_DP, false, this::toggle);

        LinearLayout middle = row();
        addKey(middle, "◀", R.string.left, KeyEvent.KEYCODE_DPAD_LEFT);
        addKey(middle, getText(R.string.select), R.string.select, KeyEvent.KEYCODE_DPAD_CENTER);
        addKey(middle, "▶", R.string.right, KeyEvent.KEYCODE_DPAD_RIGHT);

        LinearLayout bottom = row();
        addKey(bottom, "↩", R.string.back, KeyEvent.KEYCODE_BACK);
        addKey(bottom, "▼", R.string.down, KeyEvent.KEYCODE_DPAD_DOWN);
        addKey(bottom, "⌂", R.string.home, KeyEvent.KEYCODE_HOME);

        int appsWidth = 3 * BUTTON_DP + 4 * BUTTON_MARGIN_DP;
        addButton(row(), getText(R.string.apps), R.string.apps, appsWidth, false,
                () -> sendKey(KeyEvent.KEYCODE_ALL_APPS));
    }

    private LinearLayout row() {
        LinearLayout row = new LinearLayout(this);
        panel.addView(row);
        return row;
    }

    private void toggle() {
        expanded = !expanded;
        render();
    }

    private void addKey(LinearLayout row, CharSequence label, int description, int keyCode) {
        addButton(row, label, description, BUTTON_DP, keyCode == KeyEvent.KEYCODE_DPAD_CENTER,
                () -> sendKey(keyCode));
    }

    private TextView addButton(LinearLayout row, CharSequence label, int description, int width,
            boolean selected, Runnable action) {
        TextView button = new TextView(this);
        button.setText(label);
        button.setContentDescription(getText(description));
        button.setGravity(Gravity.CENTER);
        button.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        button.setTextSize(17);
        button.setTextColor(selected ? 0xff101a2a : Color.WHITE);
        button.setBackground(new RippleDrawable(ColorStateList.valueOf(0x44ffffff),
                rounded(selected ? SELECT_COLOR : BUTTON_COLOR, 11), null));
        if (action != null) {
            button.setOnClickListener(view -> action.run());
        }
        row.addView(button, buttonSize(width));
        return button;
    }

    private void makeDraggable(View handle) {
        int touchSlop = ViewConfiguration.get(this).getScaledTouchSlop();
        handle.setOnTouchListener(new View.OnTouchListener() {
            private int pointer = MotionEvent.INVALID_POINTER_ID;
            private float downX;
            private float downY;
            private int startX;
            private int startY;
            private boolean dragging;

            @Override
            public boolean onTouch(View view, MotionEvent event) {
                switch (event.getActionMasked()) {
                    case MotionEvent.ACTION_DOWN:
                        pointer = event.getPointerId(0);
                        downX = event.getRawX();
                        downY = event.getRawY();
                        startX = window.x;
                        startY = window.y;
                        dragging = false;
                        view.setPressed(true);
                        return true;
                    case MotionEvent.ACTION_MOVE:
                        int index = event.findPointerIndex(pointer);
                        if (index < 0) {
                            return true;
                        }
                        float dx = event.getRawX(index) - downX;
                        float dy = event.getRawY(index) - downY;
                        if (dragging || Math.hypot(dx, dy) > touchSlop) {
                            dragging = true;
                            view.setPressed(false);
                            moveTo(startX - Math.round(dx), startY - Math.round(dy));
                        }
                        return true;
                    case MotionEvent.ACTION_UP:
                        view.setPressed(false);
                        if (dragging) {
                            float density = getResources().getDisplayMetrics().density;
                            position.edit().putInt("right_dp", Math.round(window.x / density))
                                    .putInt("bottom_dp", Math.round(window.y / density)).apply();
                        } else if (view.isClickable()) {
                            view.performClick();
                        }
                        pointer = MotionEvent.INVALID_POINTER_ID;
                        return true;
                    case MotionEvent.ACTION_CANCEL:
                        view.setPressed(false);
                        pointer = MotionEvent.INVALID_POINTER_ID;
                        return true;
                    default:
                        return true;
                }
            }
        });
    }

    private void moveTo(int right, int bottom) {
        WindowMetrics metrics = windows.getCurrentWindowMetrics();
        Insets insets = metrics.getWindowInsets()
                .getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.ime());
        int maxX = metrics.getBounds().width() - insets.left - insets.right - panel.getWidth();
        int maxY = metrics.getBounds().height() - insets.top - insets.bottom - panel.getHeight();
        window.x = Math.max(0, Math.min(right, maxX));
        window.y = Math.max(0, Math.min(bottom, maxY));
        windows.updateViewLayout(panel, window);
    }

    private LinearLayout.LayoutParams buttonSize(int width) {
        LinearLayout.LayoutParams size = new LinearLayout.LayoutParams(dp(width), dp(BUTTON_DP));
        int margin = dp(BUTTON_MARGIN_DP);
        size.setMargins(margin, margin, margin, margin);
        return size;
    }

    private GradientDrawable rounded(int color, int radius) {
        GradientDrawable shape = new GradientDrawable();
        shape.setColor(color);
        shape.setCornerRadius(dp(radius));
        return shape;
    }

    private int dp(int dp) {
        return Math.round(dp * getResources().getDisplayMetrics().density);
    }

    private void sendKey(int keyCode) {
        // A tap on the remote can put the focused app in touch mode. Restore its keyboard
        // focus before injecting a key so the app can use that key for navigation.
        try {
            WindowManagerGlobal.getWindowManagerService()
                    .setInTouchMode(false, panel.getDisplay().getDisplayId());
        } catch (RemoteException error) {
            Log.w("R10DTabletRemote", "Failed to restore keyboard navigation", error);
        }
        long now = SystemClock.uptimeMillis();
        boolean down = injectKey(now, KeyEvent.ACTION_DOWN, keyCode);
        boolean up = injectKey(now, KeyEvent.ACTION_UP, keyCode);
        if (!down || !up) {
            Log.w("R10DTabletRemote", "Failed to inject " + KeyEvent.keyCodeToString(keyCode));
        }
    }

    private boolean injectKey(long now, int action, int keyCode) {
        KeyEvent event = new KeyEvent(now, now, action, keyCode, 0, 0,
                KeyCharacterMap.VIRTUAL_KEYBOARD, 0, KeyEvent.FLAG_FROM_SYSTEM,
                InputDevice.SOURCE_DPAD);
        return input.injectInputEvent(event, InputManager.INJECT_INPUT_EVENT_MODE_ASYNC);
    }
}
