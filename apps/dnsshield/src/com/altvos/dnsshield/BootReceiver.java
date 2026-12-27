package com.altvos.dnsshield;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

public class BootReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context context, Intent intent) {
        if (intent == null || !Intent.ACTION_BOOT_COMPLETED.equals(intent.getAction())) return;
        if (!DnsVpnService.isEnabled(context)) return;
        try {
            context.startService(new Intent(context, DnsVpnService.class)
                    .setAction(DnsVpnService.ACTION_START));
        } catch (Exception ignored) {
        }
    }
}
