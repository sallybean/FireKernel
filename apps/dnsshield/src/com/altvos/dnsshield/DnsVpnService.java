package com.altvos.dnsshield;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.VpnService;
import android.os.ParcelFileDescriptor;
import android.system.ErrnoException;
import android.system.Os;
import android.system.OsConstants;
import android.system.StructPollfd;
import android.util.Log;

import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.SocketTimeoutException;
import java.util.Arrays;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

/**
 * DNS-only VPN relay.
 *
 * The tunnel carries nothing except UDP/53 to one virtual resolver address
 * (10.111.222.2/32). Everything else on the device keeps using the normal
 * Wi-Fi path untouched. Queries are forwarded over protected sockets to
 * AdGuard DNS (94.140.14.14, fallback 94.140.15.15).
 */
public class DnsVpnService extends VpnService {
    private static final String TAG = "DnsShield";

    public static final String ACTION_START = "com.altvos.dnsshield.action.START";
    public static final String ACTION_STOP = "com.altvos.dnsshield.action.STOP";
    public static final String ACTION_STATE = "com.altvos.dnsshield.action.STATE";
    public static final String EXTRA_RUNNING = "running";
    public static final String EXTRA_MESSAGE = "message";
    public static final String PREFS = "dns_shield";
    public static final String PREF_ENABLED = "enabled";

    private static final String TUN_ADDRESS = "10.111.222.1";
    private static final String TUN_DNS = "10.111.222.2";
    private static final String[] UPSTREAM = { "94.140.14.14", "94.140.15.15" };
    private static final int DNS_PORT = 53;
    private static final int MTU = 1500;
    private static final int SOCKET_TIMEOUT_MS = 3000;
    private static final int MAX_UPSTREAM_EDNS = 1232;

    private static volatile boolean sRunning = false;
    private static volatile String sStatus = "Off";

    private ParcelFileDescriptor tunFd;
    private FileInputStream tunIn;
    private FileOutputStream tunOut;
    private final Object writeLock = new Object();
    private ExecutorService workers;
    private Thread readerThread;
    private volatile boolean running;

    public static boolean isRunning() {
        return sRunning;
    }

    public static String statusText() {
        return sStatus;
    }

    public static Intent stateIntent(Context ctx) {
        Intent i = new Intent(ACTION_STATE);
        i.setPackage(ctx.getPackageName());
        i.putExtra(EXTRA_RUNNING, sRunning);
        i.putExtra(EXTRA_MESSAGE, sStatus);
        return i;
    }

    @Override
    public void onCreate() {
        super.onCreate();
        sStatus = isEnabled(this) ? "Starting..." : "Off";
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        String action = intent != null ? intent.getAction() : null;
        if (ACTION_STOP.equals(action)) {
            setEnabled(this, false);
            stopTunnel("Off", true);
            stopSelf();
            return START_NOT_STICKY;
        }
        if (ACTION_START.equals(action)) {
            setEnabled(this, true);
        }
        startTunnel();
        return START_STICKY;
    }

    @Override
    public void onRevoke() {
        stopTunnel("Stopped by system", true);
        stopSelf();
    }

    @Override
    public void onDestroy() {
        stopTunnel("Off", true);
        super.onDestroy();
    }

    private void startTunnel() {
        synchronized (this) {
            if (running) {
                broadcast();
                return;
            }
            try {
                Builder b = new Builder();
                b.setSession("DNS Shield");
                b.setMtu(MTU);
                b.addAddress(TUN_ADDRESS, 32);
                b.addDnsServer(TUN_DNS);
                b.addRoute(TUN_DNS, 32);
                b.setBlocking(true);
                ParcelFileDescriptor fd = b.establish();
                if (fd == null) {
                    sRunning = false;
                    sStatus = "Permission required";
                    broadcast();
                    Log.w(TAG, "establish() returned null (consent missing)");
                    stopSelf();
                    return;
                }
                tunFd = fd;
                tunIn = new FileInputStream(fd.getFileDescriptor());
                tunOut = new FileOutputStream(fd.getFileDescriptor());
                running = true;
                sRunning = true;
                sStatus = "Blocking ads & trackers";
                workers = Executors.newFixedThreadPool(6);
                readerThread = new Thread(this::readLoop, "dns-shield-reader");
                readerThread.start();
                broadcast();
                Log.i(TAG, "tunnel up, dns=" + TUN_DNS);
            } catch (Exception e) {
                Log.e(TAG, "start failed", e);
                running = false;
                sRunning = false;
                sStatus = "Failed: " + e.getClass().getSimpleName();
                closeQuietly();
                broadcast();
            }
        }
    }

    private void stopTunnel(String message, boolean notifyUi) {
        Thread toJoin;
        synchronized (this) {
            running = false;
            sRunning = false;
            toJoin = readerThread;
            readerThread = null;
        }
        if (toJoin != null) {
            toJoin.interrupt();
            try {
                toJoin.join(900);
            } catch (InterruptedException ignored) {
                Thread.currentThread().interrupt();
            }
        }
        synchronized (this) {
            closeQuietly();
            if (workers != null) {
                workers.shutdownNow();
                try {
                    workers.awaitTermination(300, TimeUnit.MILLISECONDS);
                } catch (InterruptedException ignored) {
                    Thread.currentThread().interrupt();
                }
                workers = null;
            }
            sStatus = message;
        }
        if (notifyUi) {
            broadcast();
        }
        Log.i(TAG, "tunnel down: " + message);
    }

    private void closeQuietly() {
        try {
            if (tunFd != null) tunFd.close();
        } catch (IOException ignored) {
        }
        tunFd = null;
        tunIn = null;
        tunOut = null;
    }

    private void readLoop() {
        byte[] buf = new byte[32767];
        StructPollfd[] fds = new StructPollfd[1];
        fds[0] = new StructPollfd();
        FileInputStream in = tunIn;
        while (running && in != null) {
            try {
                fds[0].fd = tunFd != null ? tunFd.getFileDescriptor() : null;
                if (fds[0].fd == null) break;
                fds[0].events = (short) OsConstants.POLLIN;
                fds[0].revents = 0;
                int ready = Os.poll(fds, 500);
                if (!running) break;
                if (ready <= 0) continue;
                if ((fds[0].revents & (OsConstants.POLLERR | OsConstants.POLLHUP | OsConstants.POLLNVAL)) != 0
                        && (fds[0].revents & OsConstants.POLLIN) == 0) {
                    break;
                }
                if ((fds[0].revents & OsConstants.POLLIN) == 0) continue;
                int n = in.read(buf);
                if (n <= 0) continue;
                final byte[] pkt = Arrays.copyOf(buf, n);
                ExecutorService pool = workers;
                if (pool != null && !pool.isShutdown()) {
                    pool.execute(() -> handlePacket(pkt));
                }
            } catch (ErrnoException | IOException e) {
                if (running) {
                    Log.w(TAG, "read loop ended: " + e);
                }
                break;
            } catch (RuntimeException e) {
                Log.w(TAG, "read loop error: " + e);
            }
        }
    }

    private void handlePacket(byte[] pkt) {
        try {
            if (pkt.length < 28) return;
            int version = (pkt[0] >> 4) & 0x0F;
            if (version != 4) return;
            int ihl = (pkt[0] & 0x0F) * 4;
            if (ihl < 20 || pkt.length < ihl + 8) return;
            if ((pkt[9] & 0xFF) != 17) return;
            int totalLen = ((pkt[2] & 0xFF) << 8) | (pkt[3] & 0xFF);
            if (totalLen < ihl + 8 || totalLen > pkt.length) return;
            byte[] dst = Arrays.copyOfRange(pkt, 16, 20);
            if (!Arrays.equals(dst, ipv4(TUN_DNS))) return;
            int udp = ihl;
            int srcPort = ((pkt[udp] & 0xFF) << 8) | (pkt[udp + 1] & 0xFF);
            int dstPort = ((pkt[udp + 2] & 0xFF) << 8) | (pkt[udp + 3] & 0xFF);
            if (dstPort != DNS_PORT) return;
            int udpLen = ((pkt[udp + 4] & 0xFF) << 8) | (pkt[udp + 5] & 0xFF);
            if (udpLen < 8 + 12) return;
            int qlen = Math.min(udpLen - 8, totalLen - (ihl + 8));
            if (qlen < 12) return;
            byte[] query = Arrays.copyOfRange(pkt, ihl + 8, ihl + 8 + qlen);
            if ((query[2] & 0x80) != 0) return; // not a query
            clampEdns(query);

            byte[] answer = forward(query);
            if (answer == null) {
                answer = servfail(query);
            }
            if (answer == null || answer.length < 12) return;

            byte[] response = buildResponse(pkt, ihl, totalLen, srcPort, answer);
            if (response == null) return;
            synchronized (writeLock) {
                FileOutputStream out = tunOut;
                if (out != null && running) {
                    out.write(response);
                }
            }
        } catch (RuntimeException | IOException e) {
            Log.w(TAG, "packet handling error: " + e);
        }
    }

    private byte[] forward(byte[] query) {
        for (String up : UPSTREAM) {
            DatagramSocket sock = null;
            try {
                sock = new DatagramSocket();
                if (!protect(sock)) {
                    Log.w(TAG, "protect() refused for upstream " + up);
                }
                sock.setSoTimeout(SOCKET_TIMEOUT_MS);
                InetAddress addr = InetAddress.getByName(up);
                sock.send(new DatagramPacket(query, query.length, addr, DNS_PORT));
                byte[] rbuf = new byte[4096];
                DatagramPacket in = new DatagramPacket(rbuf, rbuf.length);
                sock.receive(in);
                int len = in.getLength();
                if (len < 12) continue;
                if (!addr.equals(in.getAddress())) continue;
                if (rbuf[0] != query[0] || rbuf[1] != query[1]) continue;
                if ((rbuf[2] & 0x80) == 0) continue;
                return Arrays.copyOf(rbuf, len);
            } catch (SocketTimeoutException te) {
                Log.w(TAG, "upstream timeout " + up);
            } catch (Exception e) {
                Log.w(TAG, "upstream error " + up + ": " + e);
            } finally {
                if (sock != null) sock.close();
            }
        }
        return null;
    }

    private static byte[] servfail(byte[] query) {
        if (query.length < 12) return null;
        int qd = ((query[4] & 0xFF) << 8) | (query[5] & 0xFF);
        int p = 12;
        for (int i = 0; i < qd && p < query.length; i++) {
            while (p < query.length) {
                int l = query[p] & 0xFF;
                p++;
                if (l == 0) break;
                if ((l & 0xC0) != 0) return null;
                p += l;
            }
            if (p + 4 > query.length) return null;
            p += 4;
        }
        if (p > query.length) return null;
        byte[] r = Arrays.copyOf(query, p);
        r[2] = (byte) ((r[2] & 0x79) | 0x80); // QR=1, keep opcode + RD
        r[3] = (byte) 0x82;                   // RA=1, RCODE=SERVFAIL
        r[6] = 0; r[7] = 0;                   // ANCOUNT
        r[8] = 0; r[9] = 0;                   // NSCOUNT
        r[10] = 0; r[11] = 0;                 // ARCOUNT
        return r;
    }

    private byte[] buildResponse(byte[] request, int ihl, int requestLen, int clientPort, byte[] dns) {
        int dnsLen = dns.length;
        if (dnsLen > 65507) return null;
        int iplen = ihl + 8 + dnsLen;
        if (iplen > MTU) {
            // Never fragment inside the tunnel: truncate cleanly and let the
            // resolver retry a smaller query (EDNS is clamped above).
            dnsLen = MTU - ihl - 8;
            dns = Arrays.copyOf(dns, dnsLen);
            if (dnsLen >= 12) {
                dns[2] = (byte) (dns[2] | 0x02); // TC
            }
            iplen = ihl + 8 + dnsLen;
        }
        byte[] out = new byte[iplen];
        System.arraycopy(request, 0, out, 0, ihl);
        out[0] = (byte) 0x45;
        out[1] = 0;
        out[2] = (byte) ((iplen >> 8) & 0xFF);
        out[3] = (byte) (iplen & 0xFF);
        out[4] = 0;
        out[5] = 0;
        out[6] = 0x40;
        out[7] = 0;
        out[8] = 64;
        out[9] = 17;
        out[10] = 0;
        out[11] = 0;
        // src = virtual DNS, dst = original client
        byte[] dnsIp = ipv4(TUN_DNS);
        out[12] = dnsIp[0]; out[13] = dnsIp[1]; out[14] = dnsIp[2]; out[15] = dnsIp[3];
        System.arraycopy(request, 12, out, 16, 4);
        int csum = ipChecksum(out, 0, ihl);
        out[10] = (byte) ((csum >> 8) & 0xFF);
        out[11] = (byte) (csum & 0xFF);

        int u = ihl;
        out[u] = 0;
        out[u + 1] = (byte) DNS_PORT;
        out[u + 2] = (byte) ((clientPort >> 8) & 0xFF);
        out[u + 3] = (byte) (clientPort & 0xFF);
        int ulen = 8 + dnsLen;
        out[u + 4] = (byte) ((ulen >> 8) & 0xFF);
        out[u + 5] = (byte) (ulen & 0xFF);
        out[u + 6] = 0;
        out[u + 7] = 0; // IPv4 UDP checksum 0 is legal ("not computed")
        System.arraycopy(dns, 0, out, u + 8, dnsLen);
        return out;
    }

    private static int ipChecksum(byte[] data, int off, int len) {
        long sum = 0;
        for (int i = 0; i + 1 < len; i += 2) {
            sum += ((data[off + i] & 0xFF) << 8) | (data[off + i + 1] & 0xFF);
        }
        if ((len & 1) != 0) {
            sum += (data[off + len - 1] & 0xFF) << 8;
        }
        while ((sum >> 16) != 0) {
            sum = (sum & 0xFFFF) + (sum >> 16);
        }
        return (int) (~sum & 0xFFFF);
    }

    private static void clampEdns(byte[] q) {
        if (q.length < 12) return;
        int qd = ((q[4] & 0xFF) << 8) | (q[5] & 0xFF);
        int ar = ((q[10] & 0xFF) << 8) | (q[11] & 0xFF);
        if (ar <= 0) return;
        int p = 12;
        int end = q.length;
        for (int i = 0; i < qd && p < end; i++) {
            while (p < end) {
                int l = q[p] & 0xFF;
                p++;
                if (l == 0) break;
                if ((l & 0xC0) != 0) return; // compressed question name: bail
                p += l;
            }
            if (p + 4 > end) return;
            p += 4;
        }
        if (p + 11 > end) return;
        if ((q[p] & 0xFF) == 0) {
            int type = ((q[p + 1] & 0xFF) << 8) | (q[p + 2] & 0xFF);
            if (type == 41) {
                q[p + 4] = (byte) ((MAX_UPSTREAM_EDNS >> 8) & 0xFF);
                q[p + 5] = (byte) (MAX_UPSTREAM_EDNS & 0xFF);
            }
        }
    }

    private static byte[] ipv4(String ip) {
        String[] parts = ip.split("\\.");
        byte[] out = new byte[4];
        for (int i = 0; i < 4; i++) {
            out[i] = (byte) (Integer.parseInt(parts[i]) & 0xFF);
        }
        return out;
    }

    private void broadcast() {
        Intent i = stateIntent(this);
        sendBroadcast(i);
    }

    public static boolean isEnabled(Context ctx) {
        return prefs(ctx).getBoolean(PREF_ENABLED, false);
    }

    public static void setEnabled(Context ctx, boolean enabled) {
        prefs(ctx).edit().putBoolean(PREF_ENABLED, enabled).apply();
    }

    private static SharedPreferences prefs(Context ctx) {
        return ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }
}
