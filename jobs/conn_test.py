import os, sys, socket, time
from adb_shell.adb_device import AdbDeviceTcp
from adb_shell.auth.sign_cryptography import CryptographySigner

IP = '192.168.1.50'
KEY = os.path.expanduser('~/.android/adbkey')
print('tcp check...')
for a in range(3):
    s = socket.socket(); s.settimeout(4)
    try:
        s.connect((IP, 5555)); print('tcp open', s.getsockname()); s.close(); break
    except Exception as e:
        print('tcp fail', type(e).__name__, e); time.sleep(2)
else:
    sys.exit(3)
for a in range(4):
    try:
        dev = AdbDeviceTcp(IP, 5555, default_transport_timeout_s=15.0)
        ok = dev.connect(rsa_keys=[CryptographySigner(KEY)], auth_timeout_s=20.0, read_timeout_s=20.0)
        print('connect', a, ok)
        if ok:
            out = dev.shell('input keyevent KEYCODE_WAKEUP; getprop ro.product.model; dumpsys power | grep mWakefulness', read_timeout_s=20.0)
            print(out)
            dev.close(); sys.exit(0)
    except Exception as e:
        print('fail', a, type(e).__name__, e)
    time.sleep(3)
sys.exit(2)
