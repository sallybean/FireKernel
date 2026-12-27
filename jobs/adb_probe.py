import subprocess, sys

ADB = '/opt/homebrew/bin/adb'
IP = '192.168.1.50:5555'


def run(*args, timeout=60):
    print('$ adb', ' '.join(args), flush=True)
    try:
        p = subprocess.run([ADB, *args], capture_output=True, text=True, timeout=timeout)
        print(p.stdout.rstrip())
        if p.stderr.strip():
            print('ERR:', p.stderr.rstrip())
        print('rc=', p.returncode, flush=True)
        return p
    except subprocess.TimeoutExpired as e:
        print('TIMEOUT', args, (e.stdout or b'')[:500], flush=True)
        return None


run('disconnect')
run('connect', IP)
run('devices')
run('shell', 'input keyevent KEYCODE_WAKEUP')
run('shell', 'getprop ro.product.device; getprop ro.build.version.fireos; dumpsys window | grep mCurrentFocus')
run('shell', 'settings get secure enabled_accessibility_services')
run('shell', 'pm list packages -d')
