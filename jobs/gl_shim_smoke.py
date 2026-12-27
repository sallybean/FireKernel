"""Smoke-test tools/adb_shim.py against the real device, including a reboot/reconnect cycle."""
import os
import subprocess
import time

ROOT = '/path/to/firetv'
SHIM = f'{ROOT}/tools/adb_shim.py'
TMP = os.environ.get('FIRE_TV_TMP', '/tmp/firetv-smoke')


def call(*args, timeout=90):
    t0 = time.time()
    p = subprocess.run([SHIM, *args], capture_output=True, text=True, timeout=timeout)
    print(f'$ shim {" ".join(args)[:100]} -> rc={p.returncode} ({time.time() - t0:.1f}s)', flush=True)
    if p.stdout.strip():
        print('  out:', p.stdout.strip()[:600].replace('\n', '\n       '), flush=True)
    if p.stderr.strip():
        print('  err:', p.stderr.strip()[:300], flush=True)
    return p


local = os.path.join(TMP, 'shim_smoke.bin')
open(local, 'wb').write(b'hello-shim-' * 100)
call('version')
call('devices')
call('get-state')
call('get-serialno')
call('shell', 'getprop ro.product.device')
call('shell', "{ if true; then echo exited; else echo running; fi; } 2>/dev/null")
call('shell', 'rm -f /data/local/tmp/shim_smoke.bin; sync')
call('push', local, '/data/local/tmp/shim_smoke.bin')
call('shell', 'wc -c < /data/local/tmp/shim_smoke.bin; rm -f /data/local/tmp/shim_smoke.bin')

print('== reboot test', flush=True)
t0 = time.time()
p = subprocess.run([SHIM, 'shell', 'svc power reboot >/dev/null 2>&1 || reboot'], capture_output=True, text=True, timeout=30)
print('  reboot cmd rc=', p.returncode, 'out=', p.stdout.strip()[:120], 'err=', p.stderr.strip()[:120], flush=True)
time.sleep(4)
recovered = False
for i in range(120):
    try:
        p = subprocess.run([SHIM, 'get-state'], capture_output=True, text=True, timeout=20)
        st = (p.stdout or '').strip()
        if st == 'device':
            bc = subprocess.run([SHIM, 'shell', 'getprop sys.boot_completed'], capture_output=True, text=True, timeout=20).stdout.strip()
            if bc == '1':
                recovered = True
                print(f'RECOVERED after {time.time() - t0:.1f}s (poll {i})', flush=True)
                break
    except Exception as e:
        pass
    time.sleep(2)
print('reboot_recovered=', recovered, flush=True)
call('shell', 'dumpsys window | grep -m2 mCurrentFocus')
print('DONE', flush=True)
