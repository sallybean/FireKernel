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

print('== logcat -c'); print(run('logcat -c'))
print('== put'); print(repr(run("settings put secure enabled_accessibility_services 'com.gathin.tvhome/com.gathin.tvhome.HomeRedirectService'")))
print('== get immediate'); print(repr(run('settings get secure enabled_accessibility_services')))
time.sleep(1)
print('== get 1s'); print(repr(run('settings get secure enabled_accessibility_services')))
print('== put accessibility_enabled'); print(repr(run('settings put secure accessibility_enabled 1')))
time.sleep(1)
print('== get enabled'); print(repr(run('settings get secure accessibility_enabled')))
print('== logcat access')
print(run("logcat -d -v time | grep -iE 'AccessibilityManagerService|AccessibilitySettings|SettingsProvider|gathin|tvhome' | tail -60"))
print('== dumpsys accessibility')
print(run('dumpsys accessibility | head -40'))
print('== package dump')
print(run("dumpsys package com.gathin.tvhome | grep -iE 'HomeRedirect|PhotoDream|service' | head -20"))
dev.close()
