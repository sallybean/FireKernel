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
run(dev, 'logcat -c')
run(dev, 'input keyevent KEYCODE_HOME')
time.sleep(1.5)
print('== focus')
print(run(dev, 'dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -4').strip())
print('== recent activities\n', run(dev, "dumpsys activity activities | grep -E 'ResumedActivity|mFocusedActivity|Hist #|Task id|gathin|HomeActivity' | head -40"))
print('== logcat timeline')
log = run(dev, 'logcat -d -v time -t 500')
keep = []
for line in log.splitlines():
    low = line.lower()
    if any(k in low for k in ['activitymanager', 'activitytaskmanager', 'windowmanager', 'homerredirect', 'homedirect', 'gathin', 'am_', 'customhome', 'start u0', 'displayed', 'homeactivity']):
        keep.append(line)
print('\n'.join(keep[-80:]))
print('== task stack gathin')
print(run(dev, "dumpsys activity | grep -A5 -B2 'gathin' | head -60"))
dev.close()
