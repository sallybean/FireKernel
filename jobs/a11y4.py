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

def run(dev, cmd, t=25.0):
    out = dev.shell(cmd, read_timeout_s=t, timeout_s=t + 20.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out

def show(dev, t, c):
    print(f'== {t}'); print(run(dev, c).rstrip())

dev = conn()
run(dev, 'input keyevent KEYCODE_WAKEUP')
show(dev, 'put foo/bar', "settings put secure enabled_accessibility_services 'foo/bar'; settings get secure enabled_accessibility_services")
show(dev, 'put our service', "settings put secure enabled_accessibility_services 'com.gathin.tvhome/com.gathin.tvhome.HomeRedirectService'; settings get secure enabled_accessibility_services")
time.sleep(1)
show(dev, 'read after 1s', "settings get secure enabled_accessibility_services")
show(dev, 'accessibility_enabled toggle', "settings put secure accessibility_enabled 0; settings get secure accessibility_enabled; settings put secure accessibility_enabled 1; settings get secure accessibility_enabled")
show(dev, 'list users', "pm list users")
show(dev, 'dumpsys a11y', "dumpsys accessibility | head -12")
dev.close()
