import os, sys, time
from adb_shell.adb_device import AdbDeviceTcp
from adb_shell.auth.sign_cryptography import CryptographySigner

IP = '192.168.1.50'
KEY = os.path.expanduser('~/.android/adbkey')

dev = AdbDeviceTcp(IP, 5555, default_transport_timeout_s=10.0)
if not dev.connect(rsa_keys=[CryptographySigner(KEY)], auth_timeout_s=20.0, read_timeout_s=20.0):
    sys.exit('adb connect failed')

def run(cmd, t=30.0):
    out = dev.shell(cmd, read_timeout_s=t, timeout_s=t + 30.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out

print('== crash buffer')
print(run('logcat -d -b crash -t 100 2>&1 | tail -40'))
print('== all buffers grep gathin/fatal')
print(run("logcat -d -t 2000 2>&1 | grep -iE 'gathin|tvhome|FATAL|AndroidRuntime' | tail -30"))
print('== put then immediate dumpsys')
print(run("settings put secure enabled_accessibility_services com.gathin.tvhome/com.gathin.tvhome.HomeRedirectService"))
print(run("settings get secure enabled_accessibility_services"))
print(run("dumpsys accessibility | head -12"))
print('== all buffers tail')
print(run("logcat -d -t 1500 2>&1 | grep -iE 'accessib' | tail -30"))
dev.close()
