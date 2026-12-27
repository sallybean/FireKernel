"""Read-only probe: what happened to the detached altvOS assemble on device."""
import os, sys, time
from adb_shell.adb_device import AdbDeviceTcp
from adb_shell.auth.sign_cryptography import CryptographySigner

IP = '192.168.1.50'
KEY = os.path.expanduser('~/.android/adbkey')


def conn():
    for a in range(4):
        try:
            dev = AdbDeviceTcp(IP, 5555, default_transport_timeout_s=15.0)
            if dev.connect(rsa_keys=[CryptographySigner(KEY)], auth_timeout_s=20.0, read_timeout_s=20.0):
                return dev
        except Exception as e:
            print('conn fail', a, type(e).__name__, e)
        time.sleep(2)
    sys.exit('adb connect failed')


def run(dev, cmd, t=30.0):
    out = dev.shell(cmd, read_timeout_s=t, timeout_s=t + 20.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out


dev = conn()
print('== uptime/date')
print(run(dev, 'cat /proc/uptime; date').strip())
print('== /data/local/tmp altvos files')
print(run(dev, 'ls -la /data/local/tmp/ | grep -iE "altvos|parts"').strip())
print('== markers')
print(run(dev, 'for f in altvos.assemble.done altvos.assemble.rc altvos.md5 altvos_install.done altvos_install.rc altvos_install.out; do '
               'p=/data/local/tmp/$f; if [ -f $p ]; then echo "$f: $(cat $p)"; else echo "$f: MISSING"; fi; done').strip())
print('== parts dir')
print(run(dev, 'ls /data/local/tmp/altvos_parts 2>/dev/null | wc -l; du -sh /data/local/tmp/altvos_parts 2>/dev/null; '
               'ls -la /data/local/tmp/altvos_parts 2>/dev/null | head -4; ls -la /data/local/tmp/altvos_parts 2>/dev/null | tail -3').strip())
print('== df')
print(run(dev, 'df -k /data /data/local/tmp 2>/dev/null; df -k /data | tail -2').strip())
print('== procs')
print(run(dev, 'ps | grep -E "sh -c|cat |base64|md5sum|pm |altvos" | grep -v grep').strip())
print('== generated sizes')
print(run(dev, 'ls -la /data/local/tmp/altvos.apk /data/local/tmp/altvos.apk.b64 2>&1').strip())
print('== logcat tail (errors)')
print(run(dev, 'logcat -d -v time -t 120 | grep -iE "altvos|pm |PackageManager|installd|No space|ENOSPC|killed|lowmemory" | tail -25').strip())
dev.close()
