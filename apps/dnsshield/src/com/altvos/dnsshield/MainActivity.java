package com.altvos.dnsshield;

import android.app.Activity;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.res.ColorStateList;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.RadialGradient;
import android.graphics.Shader;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.StateListDrawable;
import android.net.VpnService;
import android.os.Bundle;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.Window;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;

public class MainActivity extends Activity {
    private static final int REQ_VPN = 1001;
    private static final int ACCENT = 0xFF7FE3C4;
    private static final int BG_TOP = 0xFF0A0E15;
    private static final int BG_BOTTOM = 0xFF141C2B;
    private static final int CARD_TOP = 0xE61B2638;
    private static final int CARD_BOTTOM = 0xD9111826;
    private static final int TEXT_PRIMARY = 0xFFF4F7FB;
    private static final int TEXT_SECONDARY = 0xFFAEB9CA;
    private static final int TEXT_DIM = 0xFF7C8799;

    private TextView statusTitle;
    private TextView statusDetail;
    private View statusDot;
    private Button toggleButton;
    private final BroadcastReceiver stateReceiver = new BroadcastReceiver() {
        @Override
        public void onReceive(Context context, Intent intent) {
            updateUi();
        }
    };

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        Window w = getWindow();
        w.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        setContentView(buildUi());
        toggleButton.requestFocus();
    }

    @Override
    protected void onStart() {
        super.onStart();
        registerReceiver(stateReceiver, new IntentFilter(DnsVpnService.ACTION_STATE));
        updateUi();
        maybeResumeTunnel();
    }

    @Override
    protected void onStop() {
        try {
            unregisterReceiver(stateReceiver);
        } catch (IllegalArgumentException ignored) {
        }
        super.onStop();
    }

    private void maybeResumeTunnel() {
        if (DnsVpnService.isRunning() || !DnsVpnService.isEnabled(this)) return;
        if (VpnService.prepare(this) == null) {
            startService(new Intent(this, DnsVpnService.class).setAction(DnsVpnService.ACTION_START));
        }
    }

    private View buildUi() {
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(BG_TOP);
        GradientDrawable pageBg = new GradientDrawable(
                GradientDrawable.Orientation.TOP_BOTTOM,
                new int[] { BG_TOP, BG_BOTTOM });
        root.setBackground(pageBg);
        root.addView(new GlowView(this));

        LinearLayout card = new LinearLayout(this);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setPadding(dp(52), dp(30), dp(52), dp(26));
        GradientDrawable cardBg = new GradientDrawable(
                GradientDrawable.Orientation.TL_BR,
                new int[] { CARD_TOP, CARD_BOTTOM });
        cardBg.setCornerRadius(dp(30));
        cardBg.setStroke(dp(1), 0x33FFFFFF);
        card.setBackground(cardBg);
        card.setElevation(dp(16));

        FrameLayout.LayoutParams cardLp = new FrameLayout.LayoutParams(dp(880), FrameLayout.LayoutParams.WRAP_CONTENT);
        cardLp.gravity = Gravity.CENTER;
        root.addView(card, cardLp);

        TextView eyebrow = text("ALTVOS  /  NETWORK", 13, ACCENT, Typeface.BOLD);
        eyebrow.setLetterSpacing(0.26f);
        card.addView(eyebrow);

        TextView title = text("DNS Shield", 40, TEXT_PRIMARY, Typeface.NORMAL);
        title.setTypeface(Typeface.create("sans-serif-light", Typeface.NORMAL));
        LinearLayout.LayoutParams titleLp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        titleLp.topMargin = dp(6);
        card.addView(title, titleLp);

        TextView sub = text("Ad and tracker blocking for this Fire TV.\nA private DNS relay — no accounts, no analytics, no third-party apps.", 17, TEXT_SECONDARY, Typeface.NORMAL);
        sub.setLineSpacing(dp(5), 1f);
        LinearLayout.LayoutParams subLp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        subLp.topMargin = dp(6);
        card.addView(sub, subLp);

        View divider = new View(this);
        divider.setBackgroundColor(0x22FFFFFF);
        LinearLayout.LayoutParams divLp = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(1));
        divLp.topMargin = dp(16);
        card.addView(divider, divLp);

        LinearLayout statusPanel = new LinearLayout(this);
        statusPanel.setOrientation(LinearLayout.HORIZONTAL);
        statusPanel.setGravity(Gravity.CENTER_VERTICAL);
        statusPanel.setPadding(dp(22), dp(18), dp(22), dp(18));
        GradientDrawable statusBg = new GradientDrawable();
        statusBg.setShape(GradientDrawable.RECTANGLE);
        statusBg.setCornerRadius(dp(20));
        statusBg.setColor(0x16FFFFFF);
        statusBg.setStroke(dp(1), 0x1FFFFFFF);
        statusPanel.setBackground(statusBg);
        LinearLayout.LayoutParams statusLp = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        statusLp.topMargin = dp(14);
        card.addView(statusPanel, statusLp);

        statusDot = new View(this);
        LinearLayout.LayoutParams dotLp = new LinearLayout.LayoutParams(dp(14), dp(14));
        dotLp.leftMargin = dp(4);
        statusPanel.addView(statusDot, dotLp);

        LinearLayout statusText = new LinearLayout(this);
        statusText.setOrientation(LinearLayout.VERTICAL);
        LinearLayout.LayoutParams stLp = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
        stLp.leftMargin = dp(18);
        statusPanel.addView(statusText, stLp);

        statusTitle = text("Off", 22, TEXT_PRIMARY, Typeface.BOLD);
        statusTitle.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        statusText.addView(statusTitle);

        statusDetail = text("Turn on to filter DNS queries on this Fire TV.", 15, TEXT_SECONDARY, Typeface.NORMAL);
        LinearLayout.LayoutParams detLp = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        detLp.topMargin = dp(2);
        statusText.addView(statusDetail, detLp);

        addInfoRow(card, "UPSTREAM", "AdGuard DNS  ·  94.140.14.14  /  94.140.15.15", 14);
        addInfoRow(card, "SCOPE", "DNS only (UDP 53). Every other connection is untouched.", 8);
        addInfoRow(card, "PRIVACY", "Queries go straight to the resolver. Nothing stored here.", 8);

        toggleButton = new Button(this);
        toggleButton.setAllCaps(true);
        toggleButton.setTextSize(TypedValue.COMPLEX_UNIT_SP, 20);
        toggleButton.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        toggleButton.setLetterSpacing(0.06f);
        toggleButton.setGravity(Gravity.CENTER);
        toggleButton.setFocusable(true);
        toggleButton.setFocusableInTouchMode(true);
        toggleButton.setStateListAnimator(null);
        StateListDrawable btnBg = new StateListDrawable();
        btnBg.addState(new int[] { android.R.attr.state_pressed }, rounded(0xFF6CD9BA, 0, 0, 20));
        btnBg.addState(new int[] { android.R.attr.state_focused }, rounded(ACCENT, 0, 0, 20));
        btnBg.addState(new int[] {}, rounded(0x1FFFFFFF, 0x55FFFFFF, 1, 20));
        toggleButton.setBackground(btnBg);
        toggleButton.setTextColor(new ColorStateList(
                new int[][] {
                        new int[] { android.R.attr.state_pressed },
                        new int[] { android.R.attr.state_focused },
                        new int[] {}
                },
                new int[] { 0xFF07131A, 0xFF07131A, 0xFFFFFFFF }));
        LinearLayout.LayoutParams btnLp = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(60));
        btnLp.topMargin = dp(16);
        card.addView(toggleButton, btnLp);
        toggleButton.setOnClickListener(v -> onToggle());
        toggleButton.setOnFocusChangeListener((v, hasFocus) -> v.animate()
                .scaleX(hasFocus ? 1.03f : 1f)
                .scaleY(hasFocus ? 1.03f : 1f)
                .setDuration(150)
                .start());

        TextView footer = text("DNS Shield 1.0  ·  fits Fire OS 6  ·  no accounts, no telemetry", 12, TEXT_DIM, Typeface.NORMAL);
        footer.setLetterSpacing(0.08f);
        footer.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams footLp = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        footLp.topMargin = dp(10);
        card.addView(footer, footLp);

        return root;
    }

    private void addInfoRow(LinearLayout parent, String label, String value, int topMargin) {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout.LayoutParams rowLp = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        rowLp.topMargin = dp(topMargin);
        parent.addView(row, rowLp);

        TextView l = text(label, 12, TEXT_DIM, Typeface.BOLD);
        l.setLetterSpacing(0.18f);
        LinearLayout.LayoutParams lLp = new LinearLayout.LayoutParams(dp(112), LinearLayout.LayoutParams.WRAP_CONTENT);
        row.addView(l, lLp);

        TextView v = text(value, 15, 0xFFD5DCE8, Typeface.NORMAL);
        v.setLineSpacing(dp(2), 1f);
        LinearLayout.LayoutParams vLp = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
        row.addView(v, vLp);
    }

    private void onToggle() {
        if (DnsVpnService.isRunning()) {
            startService(new Intent(this, DnsVpnService.class).setAction(DnsVpnService.ACTION_STOP));
            statusTitle.setText("Stopping…");
            return;
        }
        DnsVpnService.setEnabled(this, true);
        Intent prep = VpnService.prepare(this);
        if (prep != null) {
            startActivityForResult(prep, REQ_VPN);
        } else {
            startShield();
        }
    }

    private void startShield() {
        startService(new Intent(this, DnsVpnService.class).setAction(DnsVpnService.ACTION_START));
        statusTitle.setText("Starting…");
        statusDetail.setText("Bringing the tunnel up.");
        toggleButton.postDelayed(this::updateUi, 600);
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQ_VPN) {
            if (resultCode == RESULT_OK) {
                startShield();
            } else {
                DnsVpnService.setEnabled(this, false);
                updateUi();
            }
        }
    }

    private void updateUi() {
        if (statusTitle == null) return;
        boolean running = DnsVpnService.isRunning();
        String status = DnsVpnService.statusText();
        GradientDrawable dot = new GradientDrawable();
        dot.setShape(GradientDrawable.OVAL);
        if (running) {
            dot.setColor(ACCENT);
            statusTitle.setText("Active");
            statusDetail.setText("Ads and trackers are blocked via AdGuard DNS.");
            toggleButton.setText("TURN OFF");
        } else if ("Permission required".equals(status)) {
            dot.setColor(0xFFF0B45A);
            statusTitle.setText("Permission needed");
            statusDetail.setText("Android asks once to allow the VPN connection.");
            toggleButton.setText("TURN ON");
        } else {
            dot.setColor(0xFF5B6576);
            statusTitle.setText("Off");
            statusDetail.setText("Turn on to filter DNS queries on this Fire TV.");
            toggleButton.setText("TURN ON");
        }
        statusDot.setBackground(dot);
    }

    private GradientDrawable rounded(int fill, int stroke, int strokeDp, int radiusDp) {
        GradientDrawable g = new GradientDrawable();
        g.setShape(GradientDrawable.RECTANGLE);
        g.setCornerRadius(dp(radiusDp));
        g.setColor(fill);
        if (strokeDp > 0) g.setStroke(dp(strokeDp), stroke);
        return g;
    }

    private TextView text(String s, int sp, int color, int style) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextSize(TypedValue.COMPLEX_UNIT_SP, sp);
        t.setTextColor(color);
        t.setTypeface(Typeface.create("sans-serif", style));
        t.setIncludeFontPadding(false);
        return t;
    }

    private int dp(int v) {
        return Math.round(TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v, getResources().getDisplayMetrics()));
    }

    /** Soft ambient glow behind the glass card. */
    private static final class GlowView extends View {
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Paint halo = new Paint(Paint.ANTI_ALIAS_FLAG);

        GlowView(Context ctx) {
            super(ctx);
            paint.setShader(null);
            halo.setShader(null);
            setWillNotDraw(false);
        }

        @Override
        protected void onSizeChanged(int w, int h, int oldw, int oldh) {
            super.onSizeChanged(w, h, oldw, oldh);
            if (w <= 0 || h <= 0) return;
            float cx = w * 0.5f;
            float cy = h * 0.44f;
            float radius = Math.max(w, h) * 0.48f;
            paint.setShader(new RadialGradient(cx, cy, radius,
                    new int[] { 0x3A7FE3C4, 0x1A4F9FE0, 0x000B0F16 },
                    new float[] { 0f, 0.45f, 1f }, Shader.TileMode.CLAMP));
            halo.setShader(new RadialGradient(w * 0.82f, h * 0.12f, radius * 0.6f,
                    new int[] { 0x285E8CFF, 0x000B0F16 },
                    new float[] { 0f, 1f }, Shader.TileMode.CLAMP));
        }

        @Override
        protected void onDraw(Canvas canvas) {
            canvas.drawRect(0, 0, getWidth(), getHeight(), halo);
            canvas.drawRect(0, 0, getWidth(), getHeight(), paint);
        }
    }
}
