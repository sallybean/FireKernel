import os, sys, time
from adb_shell.adb_device import AdbDeviceTcp
from adb_shell.auth.sign_cryptography import CryptographySigner

IP = '192.168.1.50'
KEY = os.path.expanduser('~/.android/adbkey')
APK = '/path/to/firetv/fire-tv-cleanup/launcher/app/build/outputs/apk/debug/app-debug.apk'
REMOTE = '/data/local/tmp/tvhome.apk'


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
run(dev, 'input keyevent KEYCODE_WAKEUP')
print('== push')
run(dev, f'rm -f {REMOTE} {REMOTE}.b64')
try:
    dev.push(APK, REMOTE, transport_timeout_s=300.0, read_timeout_s=300.0)
    print('sync push ok')
except Exception as e:
    print('sync push failed:', type(e).__name__, e)
    import base64
    data = open(APK, 'rb').read()
    CHUNK = 48 * 1024
    n = (len(data) + CHUNK - 1) // CHUNK
    for i in range(n):
        part = base64.b64encode(data[i * CHUNK:(i + 1) * CHUNK]).decode()
        out = run(dev, f"echo '{part}' >> {REMOTE}.b64 && echo ok{i}", t=60.0)
        if f'ok{i}' not in out:
            sys.exit(f'chunk {i} failed: {out!r}')
    print(run(dev, f'base64 -d {REMOTE}.b64 > {REMOTE} && rm {REMOTE}.b64', t=120.0))

print('== remote md5/size')
print(run(dev, f'md5sum {REMOTE}; ls -l {REMOTE}').strip())
print('== local md5/size')
import hashlib
d = open(APK, 'rb').read()
print(hashlib.md5(d).hexdigest(), len(d))

print('== install -r')
print(run(dev, f'pm install -r {REMOTE}', t=120.0).strip())
print(run(dev, f'rm -f {REMOTE}'))

print('== package state')
print(run(dev, 'dumpsys package com.gathin.tvhome | grep -E "versionCode|lastUpdateTime|WRITE_SECURE_SETTINGS"').strip())
run(dev, 'pm grant com.gathin.tvhome android.permission.WRITE_SECURE_SETTINGS')

print('== a11y before')
print(run(dev, 'settings get secure enabled_accessibility_services').strip())
print(run(dev, 'dumpsys accessibility | grep -m1 -A2 "services:"').strip())

print('== start launcher + wait')
run(dev, 'am start -n com.gathin.tvhome/.MainActivity')
time.sleep(3)
print(run(dev, 'dumpsys window | grep -E "mCurrentFocus" | head -2').strip())
print(run(dev, 'dumpsys accessibility | grep -m1 -A2 "services:"').strip())

print('== clear log + press HOME')
run(dev, 'logcat -c')
run(dev, 'input keyevent KEYCODE_HOME')
time.sleep(2.0)
print(run(dev, 'dumpsys window | grep -E "mCurrentFocus" | head -2').strip())
print('== logcat')
log = run(dev, 'logcat -d -v time -t 400')
for line in log.splitlines():
    low = line.lower()
    if any(k in low for k in ['homerredirect', 'homedirect', 'gathin', 'activity start', 'start u0', 'displayed', 'homeactivity']):
        print(line)
print('== tasks gathin')
print(run(dev, "dumpsys activity activities | grep -E 'Task id|TaskRecord|gathin|HomeActivity_vNext' | head -30"))
dev.close()
