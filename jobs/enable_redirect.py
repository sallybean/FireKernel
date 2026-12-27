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
show(dev, 'self id', 'id')
show(dev, 'run-as id', 'run-as com.gathin.tvhome id')
show(dev, 'run-as put', "run-as com.gathin.tvhome settings put secure enabled_accessibility_services com.gathin.tvhome/com.gathin.tvhome.HomeRedirectService 2>&1; echo rc=$?")
show(dev, 'read back', 'settings get secure enabled_accessibility_services')
run(dev, 'settings put secure accessibility_enabled 1')
time.sleep(1)
show(dev, 'read back 1s', 'settings get secure enabled_accessibility_services')
show(dev, 'dumpsys a11y', 'dumpsys accessibility | head -15')
show(dev, 'logcat a11y', "logcat -d -t 300 | grep -iE 'accessibility|gathin|HomeRedirect' | tail -20")
dev.close()
