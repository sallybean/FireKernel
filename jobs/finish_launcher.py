import os, sys, time
from adb_shell.adb_device import AdbDeviceTcp
from adb_shell.auth.sign_cryptography import CryptographySigner

IP = '192.168.1.50'
KEY = os.path.expanduser('~/.android/adbkey')
OUT = '/path/to/firetv/logs'

dev = AdbDeviceTcp(IP, 5555, default_transport_timeout_s=10.0)
if not dev.connect(rsa_keys=[CryptographySigner(KEY)], auth_timeout_s=20.0, read_timeout_s=20.0):
    sys.exit('adb connect failed')

def run(cmd, t=30.0):
    out = dev.shell(cmd, read_timeout_s=t, timeout_s=t + 30.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out

def show(title, cmd):
    print(f'===== {title}: {cmd}')
    print(run(cmd).rstrip())

show('version', 'dumpsys package com.gathin.tvhome | grep -E "versionCode|versionName|lastUpdateTime|firstInstallTime"')
show('granted', 'dumpsys package com.gathin.tvhome | grep -E "WRITE_SECURE_SETTINGS"')

print('===== actions')
print(run('input keyevent KEYCODE_WAKEUP'))
print(run('rm -f /data/local/tmp/tvhome.apk.b64 /data/local/tmp/tvhome.apk /data/local/tmp/shot.png; echo cleaned'))
print(run('pm grant com.gathin.tvhome android.permission.WRITE_SECURE_SETTINGS'))
print(run('settings put secure enabled_accessibility_services com.gathin.tvhome/com.gathin.tvhome.HomeRedirectService'))
print(run('settings put secure accessibility_enabled 1'))
print(run('settings put secure screensaver_components com.gathin.tvhome/com.gathin.tvhome.PhotoDream'))
print(run('am start -n com.gathin.tvhome/.MainActivity'))
time.sleep(3)

show('a11y_svc', 'settings get secure enabled_accessibility_services')
show('a11y_on', 'settings get secure accessibility_enabled')
show('screensaver', 'settings get secure screensaver_components')
show('focus', 'dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -5')
show('top', 'dumpsys activity activities | grep -E "mFocusedActivity|mResumedActivity" | head -5')
show('a11y_list', 'dumpsys accessibility | grep -A6 "Enabled services" | head -12')

print('===== screenshot')
print(run('screencap -p /data/local/tmp/shot.png && ls -la /data/local/tmp/shot.png'))
try:
    dev.pull('/data/local/tmp/shot.png', os.path.join(OUT, 'shot_home.png'), timeout_s=60.0)
    print('pulled', os.path.getsize(os.path.join(OUT, 'shot_home.png')))
except Exception as e:
    print('pull failed:', type(e).__name__, e)
dev.close()
