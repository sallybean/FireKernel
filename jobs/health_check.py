"""Post-debloat health check: connectivity, crash loop scan, focus, a11y bind."""
import os
import time

from adb_shell.adb_device import AdbDeviceTcp
from adb_shell.auth.sign_cryptography import CryptographySigner

ROOT = os.environ.get('FIRE_TV_ROOT') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IP = os.environ.get('FIRE_TV_IP', '192.168.1.50')
PORT = int(os.environ.get('FIRE_TV_PORT', '5555'))
KEY = os.path.expanduser('~/.android/adbkey')


def connect():
    for a in range(5):
        try:
            d = AdbDeviceTcp(IP, PORT, default_transport_timeout_s=15.0)
            if d.connect(rsa_keys=[CryptographySigner(KEY)], auth_timeout_s=20.0, read_timeout_s=20.0):
                return d
        except Exception as e:
            print('conn fail', a, type(e).__name__, e, flush=True)
        time.sleep(2)
    raise SystemExit('adb connect failed')


def main():
    d = connect()
    def sh(cmd, t=30.0):
        out = d.shell(cmd, read_timeout_s=t, timeout_s=t + 20.0)
        return out.decode('utf-8', 'replace') if isinstance(out, bytes) else out

    print('== wake', flush=True)
    sh('input keyevent KEYCODE_WAKEUP')
    print('== uptime', flush=True)
    print(sh('uptime').strip(), flush=True)
    print('== wifi', flush=True)
    print(sh('dumpsys connectivity | grep -E "Active default network|NetworkAgentInfo|VALIDATED" | head -6').strip(), flush=True)
    print('== ip', flush=True)
    print(sh('ip addr show wlan0 | grep "inet "').strip(), flush=True)
    print('== disabled count', flush=True)
    dis = [l[8:] for l in sh('pm list packages -d').splitlines() if l.startswith('package:')]
    print(len(dis), 'disabled', flush=True)
    print('== crash / anr scan (since boot)', flush=True)
    print(sh("logcat -d -b crash -v time | tail -30").strip()[:3000], flush=True)
    print('== recent fatals', flush=True)
    out = sh("logcat -d -v time | grep -E 'FATAL EXCEPTION|AndroidRuntime: Process:|Force finishing|ANR in' | tail -20")
    print(out.strip()[:3000] or '(none)', flush=True)
    print('== focus', flush=True)
    print(sh('dumpsys window | grep -E "mCurrentFocus" | head -2').strip(), flush=True)
    print('== a11y', flush=True)
    print(sh('settings get secure enabled_accessibility_services').strip(), flush=True)
    print(sh("dumpsys accessibility | grep -E 'gathin' | head -3").strip(), flush=True)
    print('== amazon home pkg / launcher', flush=True)
    print(sh('dumpsys package com.amazon.tv.launcher | grep -E "enabled=" | head -2').strip(), flush=True)
    print('== HOME test', flush=True)
    sh('logcat -c')
    sh('input keyevent KEYCODE_HOME')
    time.sleep(2.5)
    print(sh('dumpsys window | grep -E "mCurrentFocus" | head -1').strip(), flush=True)
    print(sh("logcat -d -v time | grep -iE 'HomeRedirect|Activity start request' | tail -6").strip(), flush=True)
    sh('screencap -p /data/local/tmp/health.png && chmod 666 /data/local/tmp/health.png')
    d.pull('/data/local/tmp/health.png', f'{ROOT}/logs/health_after_debloat.png')
    print('shot saved', os.path.getsize(f'{ROOT}/logs/health_after_debloat.png'), flush=True)
    d.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
