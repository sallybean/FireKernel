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

print('== logcat tail check')
print(run('logcat -d -t 5'))
print('== dumpsys accessibility full')
print(run('dumpsys accessibility'))
print('== pkg flags')
print(run("dumpsys package com.gathin.tvhome | grep -E 'User 0|enabled=|stopped=|installed='"))
print('== try put + get in one shell')
print(run("settings put secure enabled_accessibility_services com.gathin.tvhome/.HomeRedirectService; settings get secure enabled_accessibility_services"))
print('== try colon list with amazon? list a11y-capable')
print(run("pm query-services -a android.accessibilityservice.AccessibilityService 2>&1 | head -20"))
print('== list secure a11y-ish')
print(run("settings list secure | grep -iE 'enabled|service' | head -20"))
print('== logcat after put')
print(run("logcat -d -t 400 | grep -iE 'accessibility|gathin' | tail -30"))
dev.close()
