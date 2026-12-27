import os, sys, time
from adb_shell.adb_device import AdbDeviceTcp
from adb_shell.auth.sign_cryptography import CryptographySigner

IP = '192.168.1.50'
KEY = os.path.expanduser('~/.android/adbkey')
OUT = '/path/to/firetv/logs'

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

def shot(dev, name):
    run(dev, f'screencap -p /data/local/tmp/shot.png && chmod 666 /data/local/tmp/shot.png')
    p = os.path.join(OUT, name)
    try:
        dev.pull('/data/local/tmp/shot.png', p)
        print('pulled', name, os.path.getsize(p))
    except Exception as e:
        print('pull failed', name, type(e).__name__, e)

dev = conn()
run(dev, 'input keyevent KEYCODE_WAKEUP')
print('focus before:', run(dev, 'dumpsys window | grep -E "mCurrentFocus" | head -2').strip())
shot(dev, 'ui0.png')
run(dev, 'input keyevent KEYCODE_DPAD_UP')
time.sleep(0.7)
shot(dev, 'ui1.png')
print('a11y svc:', repr(run(dev, 'settings get secure enabled_accessibility_services')))
print('focus after:', run(dev, 'dumpsys window | grep -E "mCurrentFocus" | head -2').strip())
dev.close()
