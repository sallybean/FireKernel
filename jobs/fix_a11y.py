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

show('before', 'settings get secure enabled_accessibility_services')
print('===== put --user 0')
print(run("settings --user 0 put secure enabled_accessibility_services 'com.gathin.tvhome/com.gathin.tvhome.HomeRedirectService;com.gathin.tvhome/com.gathin.tvhome.HomeRedirectService'"))
print(run("settings put secure enabled_accessibility_services 'com.gathin.tvhome/com.gathin.tvhome.HomeRedirectService'"))
print(run('settings put secure accessibility_enabled 1'))
time.sleep(1)
show('after', 'settings get secure enabled_accessibility_services')
show('list_secure_access', "settings list secure | grep -i access")
show('dump_a11y', 'dumpsys accessibility | head -60')
show('logcat', "logcat -d -t 200 | grep -iE 'gathin|tvhome|HomeRedirect|AccessibilityManagerService' | tail -30")
show('focus', 'dumpsys window | grep -E "mCurrentFocus" | head -3')

print(run('screencap -p /data/local/tmp/shot.png && chmod 666 /data/local/tmp/shot.png'))
try:
    dev.pull('/data/local/tmp/shot.png', os.path.join(OUT, 'shot_home.png'))
    print('pulled', os.path.getsize(os.path.join(OUT, 'shot_home.png')))
except Exception as e:
    print('pull failed:', type(e).__name__, e)
dev.close()
