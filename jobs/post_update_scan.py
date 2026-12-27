"""Post-OTA-check: diff disabled packages vs state file, inspect crash cause, gathin apk hash."""
import os
import time

from adb_shell.adb_device import AdbDeviceTcp
from adb_shell.auth.sign_cryptography import CryptographySigner

IP = '192.168.1.50'
KEY = os.path.expanduser('~/.android/adbkey')


def connect():
    for a in range(6):
        try:
            d = AdbDeviceTcp(IP, 5555, default_transport_timeout_s=15.0)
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

    want = set()
    p = '/path/to/firetv/backup/disabled_by_me.txt'
    for line in open(p):
        line = line.strip()
        if line and not line.startswith('#'):
            want.add(line.split()[0])
    now = set(l[8:].strip() for l in sh('pm list packages -d').splitlines() if l.startswith('package:'))
    print('state-file', len(want), 'device-disabled', len(now), flush=True)
    print('missing on device (re-enabled by update?):', sorted(want - now), flush=True)
    print('extra on device:', sorted(now - want), flush=True)

    print('== ota pkg states', flush=True)
    for pk in ['com.amazon.device.software.ota', 'com.amazon.device.software.ota.override', 'com.amazon.device.rdmapplication',
               'com.amazon.tv.forcedotaupdater.v2', 'com.amazon.tv.easyupgrade', 'com.amazon.dcp']:
        o = sh(f'dumpsys package {pk} | grep -E "enabled=|lastUpdateTime|versionName" | head -4')
        print(pk, '->', ' | '.join(x.strip() for x in o.splitlines()), flush=True)

    print('== crash cause head', flush=True)
    cr = sh('logcat -d -b crash -v time | grep -E "FATAL EXCEPTION|Process:|Caused by|NoSuchMethod|DreamController|gathin" | tail -25')
    print(cr.strip()[:3000] or '(none)', flush=True)

    print('== gathin apk', flush=True)
    gpath = sh('pm path com.gathin.tvhome').strip()
    print(gpath, flush=True)
    apk = gpath.replace('package:', '').strip()
    if apk:
        print(sh(f'md5sum {apk} 2>&1; ls -l {apk} 2>&1').strip(), flush=True)

    print('== altvos apk', flush=True)
    apath = sh('pm path com.altvos').strip()
    print(apath, flush=True)
    apk2 = apath.replace('package:', '').strip()
    if apk2:
        print(sh(f'md5sum {apk2} 2>&1; ls -l {apk2} 2>&1').strip(), flush=True)

    print('== screensaver/a11y', flush=True)
    print('screensaver:', sh('settings get secure screensaver_components').strip(), flush=True)
    print('screensaver_enabled:', sh('settings get secure screensaver_enabled').strip(), flush=True)
    print('a11y:', sh('settings get secure enabled_accessibility_services').strip(), flush=True)
    print('focus:', sh('dumpsys window | grep -E "mCurrentFocus" | head -1').strip(), flush=True)

    print('== last boot reason / uptime', flush=True)
    print(sh('uptime').strip(), flush=True)
    print(sh('getprop ro.boot.bootreason 2>/dev/null; getprop sys.boot_completed').strip(), flush=True)

    print('== logcat OTA trace', flush=True)
    print(sh("logcat -d -v time | grep -iE 'ota|update|NS6711|5908' | grep -viE 'IBlackbird|CSM|DeviceCapability' | tail -15").strip()[:2500], flush=True)

    d.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
