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

print('== a11y state before')
print(run(dev, 'dumpsys accessibility | head -25'))

print('== clear log + press HOME')
run(dev, 'logcat -c')
run(dev, 'input keyevent KEYCODE_HOME')
time.sleep(2.5)
print('focus:', run(dev, 'dumpsys window | grep -E "mCurrentFocus" | head -2').strip())
print('== logcat HomeRedirect/Accessibility')
print(run(dev, "logcat -d -t 400 | grep -iE 'HomeRedirect|AccessibilityManagerService|gathin' | tail -40"))
print('== a11y state after')
print(run(dev, 'dumpsys accessibility | head -25'))

print('== explicit start tvhome then home again via keyevent (fresh event)')
run(dev, 'am start -n com.gathin.tvhome/.MainActivity')
time.sleep(1.5)
run(dev, 'logcat -c')
run(dev, 'input keyevent KEYCODE_HOME')
time.sleep(2.5)
print('focus2:', run(dev, 'dumpsys window | grep -E "mCurrentFocus" | head -2').strip())
print(run(dev, "logcat -d -t 400 | grep -iE 'HomeRedirect|AccessibilityManagerService|gathin' | tail -40"))
dev.close()
