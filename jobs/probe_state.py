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
run(dev, 'input keyevent KEYCODE_WAKEUP')
print('== identity')
print(run(dev, 'getprop | grep -E "ro.build.description|ro.build.version|ro.product.device|ro.product.model|ro.kernel|ro.fireos|fireos|ro.build.fire|ro.build.characteristics"').strip())
print('== kernel')
print(run(dev, 'uname -a; cat /proc/version').strip())
print('== cpu')
print(run(dev, 'cat /proc/cpuinfo | grep -E "Hardware|Processor|model name" | head -5').strip())
print('== package')
print(run(dev, 'dumpsys package com.gathin.tvhome | grep -E "versionCode|versionName|lastUpdateTime|firstInstallTime"').strip())
print(run(dev, 'ls -la /data/local/tmp/ | grep -i tvhome').strip())
print('== a11y')
print(run(dev, 'settings get secure enabled_accessibility_services').strip())
print(run(dev, 'settings get secure accessibility_enabled').strip())
print('== focus')
print(run(dev, 'dumpsys window | grep -E "mCurrentFocus" | head -2').strip())
print('== ro.build.version.fireos / security patch')
print(run(dev, 'getprop ro.build.version.security_patch; getprop ro.build.version.fireos; getprop ro.build.fireos.version').strip())
print('== selinux')
print(run(dev, 'getenforce').strip())
print('== boot')
print(run(dev, 'cat /proc/uptime').strip())
dev.close()
