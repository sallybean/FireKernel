"""Read-only device identity scan for GhostLock 4.4 mantis applicability. No exploit, no state change."""
import os
import sys
import time

from adb_shell.adb_device import AdbDeviceTcp
from adb_shell.auth.sign_cryptography import CryptographySigner

IP = '192.168.1.50'
KEY = os.path.expanduser('~/.android/adbkey')

PROPS = [
    'ro.product.device', 'ro.product.model', 'ro.product.brand', 'ro.product.name',
    'ro.product.cpu.abi', 'ro.product.cpu.abi2',
    'ro.build.display.id', 'ro.build.version.incremental', 'ro.build.version.name',
    'ro.build.version.release', 'ro.build.version.sdk', 'ro.build.fingerprint',
    'ro.build.date', 'ro.build.date.utc', 'ro.build.type', 'ro.build.tags',
    'ro.boot.hardware', 'ro.board.platform', 'ro.soc.manufacturer',
    'ro.secure', 'ro.debuggable', 'ro.adb.secure',
    'ro.boot.verifiedbootstate', 'ro.boot.flash.locked', 'ro.boot.veritymode',
    'ro.boot.bootloader', 'ro.boot.serialno', 'ro.serialno',
    'ro.kernel.version', 'ro.kernel.qemu', 'ro.fireos.version',
    'ro.build.mktg.fireos', 'ro.build.characteristics',
]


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
    out_lines = []

    def sh(cmd, t=30.0):
        out = d.shell(cmd, read_timeout_s=t, timeout_s=t + 20.0)
        return out.decode('utf-8', 'replace') if isinstance(out, bytes) else out

    def emit(label, val):
        val = (val or '').strip()
        out_lines.append(f'{label}={val}')
        print(f'{label}={val}', flush=True)

    print('== uptime', flush=True)
    emit('uptime', sh('uptime'))

    print('== props', flush=True)
    for p in PROPS:
        emit(f'prop.{p}', sh(f'getprop {p}'))

    print('== uname', flush=True)
    emit('uname', sh('uname -a'))

    print('== kernel', flush=True)
    emit('proc.version', sh('cat /proc/version'))

    print('== loadavg', flush=True)
    emit('loadavg', sh('cat /proc/loadavg'))

    print('== selinux', flush=True)
    emit('getenforce', sh('getenforce'))

    print('== cpuinfo', flush=True)
    emit('cpuinfo.hardware', sh("grep -E 'Hardware|Processor|model name' /proc/cpuinfo | head -4"))

    print('== root/binaries', flush=True)
    emit('which.su', sh('which su 2>&1; ls -l /system/xbin/su /system/bin/su /sbin/su 2>&1 | head'))
    emit('which.busybox', sh('which busybox 2>&1'))
    emit('id', sh('id'))

    print('== disabled pkgs', flush=True)
    dis = [l[8:] for l in sh('pm list packages -d').splitlines() if l.startswith('package:')]
    emit('disabled.count', str(len(dis)))
    emit('ota.packages', sh("pm list packages | grep -E 'com.amazon.device.software.ota|rdmapplication'"))
    emit('ota.dumpsys', sh('dumpsys package com.amazon.device.software.ota | grep -E "enabled=" | head -3'))

    print('== altvos/gathin/screensaver', flush=True)
    emit('altvos.version', sh('dumpsys package com.altvos | grep -E "versionName|versionCode" | head -2'))
    emit('gathin.version', sh('dumpsys package com.gathin.tvhome | grep -E "versionName|versionCode" | head -2'))
    emit('screensaver', sh('settings get secure screensaver_components'))
    emit('home.activity', sh('cmd package resolve-activity --brief -c android.intent.category.HOME -a android.intent.action.MAIN 2>&1 | tail -2'))

    print('== storage', flush=True)
    emit('df.data', sh('df /data 2>&1 | tail -2'))

    print('== tmp gl dir', flush=True)
    emit('ls.gl', sh('ls -la /data/local/tmp/gl 2>&1 | head -10'))

    print('== keymaster/tee/secure', flush=True)
    emit('ls.dev', sh('ls /dev | grep -E "tee|block|mtd" | head -20'))
    emit('ls.firmware', sh('ls /system/etc/firmware 2>/dev/null | head -5'))

    print('== recent crash buffer (last 15)', flush=True)
    emit('crash.tail', sh('logcat -d -b crash -v time | tail -15')[:3000])

    print('== focus', flush=True)
    emit('focus', sh('dumpsys window | grep -E "mCurrentFocus" | head -1'))

    d.close()
    ts = time.strftime('%Y%m%d_%H%M%S')
    path = f'/path/to/firetv/backup/device_scan_{ts}.txt'
    with open(path, 'w') as f:
        f.write('\n'.join(out_lines) + '\n')
    print('saved', path, flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
