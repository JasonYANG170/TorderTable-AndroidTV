package cn.r10d.tabletpad;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;

public final class ShowPadActivity extends Activity {
    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        startForegroundService(new Intent(this, PadService.class));
        finish();
    }
}
