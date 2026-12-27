"""Phase 5: run GhostLock root.sh against the real device (LAN job).

Runs root.sh with tools/adb_shim.py + the built ARMv7 exploit + post_root.tar,
then pulls run.log and the post_root snapshot directory into logs/root_run/.
"""
import os
import shutil
import subprocess
import time

ROOT = os.environ.get('FIRE_TV_ROOT') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADB = os.environ.get('ADB_SHIM', f'{ROOT}/tools/adb')
EXPLOIT = os.environ.get('GHOSTLOCK_BIN', f'{ROOT}/refs/ghostlock44/build/ghostlock_root')
ROOT_SH = os.environ.get('GHOSTLOCK_ROOT_SH', f'{ROOT}/refs/ghostlock44/root.sh')
TAR = os.environ.get('GHOSTLOCK_TAR', f'{ROOT}/refs/ghostlock44/post_root.tar')
SERIAL = os.environ.get('ANDROID_SERIAL', f"{os.environ.get('FIRE_TV_IP', '192.168.1.50')}:{os.environ.get('FIRE_TV_PORT', '5555')}")
OUT = f'{ROOT}/logs/root_run'
TRIES = os.environ.get('ROOT_TRIES', '3')

os.makedirs(OUT, exist_ok=True)
if not os.path.exists(TAR):
    # Fall back to the tracked (scrubbed) post_root.sh packed the way GhostLock's root.sh expects.
    TAR = f'{OUT}/post_root.tar'
    subprocess.run(['tar', '-C', f'{ROOT}/root', '-cf', TAR, 'post_root.sh'], check=True)
env = dict(os.environ)
env.update({
    'ADB': ADB,
    'EXPLOIT': EXPLOIT,
    'ANDROID_SERIAL': SERIAL,
    'SHIM_ADB_IP': os.environ.get('FIRE_TV_IP', '192.168.1.50'),
    'SHIM_ADB_PORT': os.environ.get('FIRE_TV_PORT', '5555'),
    'SETTLE': os.environ.get('SETTLE', '25'),
})


def shim(*args, timeout=90):
    return subprocess.run([ADB, *args], capture_output=True, text=True, timeout=timeout)


print('starting root.sh tries=%s' % TRIES, flush=True)
t0 = time.time()
p = subprocess.run(['sh', ROOT_SH, TAR, TRIES], env=env, capture_output=True, text=True, timeout=1500)
print(f'root.sh rc={p.returncode} elapsed={time.time() - t0:.1f}s', flush=True)
open(f'{OUT}/root_sh.out', 'w').write(p.stdout)
open(f'{OUT}/root_sh.err', 'w').write(p.stderr)
print('--- root.sh stdout ---', flush=True)
print(p.stdout[-6000:], flush=True)
print('--- root.sh stderr ---', flush=True)
print(p.stderr[-3000:], flush=True)

# Pull exploit run log and post_root snapshot after reconnect.
for i in range(10):
    s = shim('get-state')
    if s.stdout.strip() == 'device':
        break
    time.sleep(3)

for remote, local in [
    ('/data/local/tmp/gl/run.log', f'{OUT}/run.log'),
    ('/data/local/tmp/post_root', f'{OUT}/snapshot'),
]:
    try:
        q = shim('shell', f'if [ -e {remote} ]; then tar -C $(dirname {remote}) -cf - $(basename {remote}) | base64; fi', timeout=120)
        print(f'pull {remote}: rc={q.returncode} bytes={len(q.stdout)}', flush=True)
        if remote.endswith('run.log'):
            open(local, 'w').write(q.stdout)
        else:
            raw = f'{OUT}/snapshot.b64'
            open(raw, 'w').write(q.stdout)
    except Exception as e:
        print('pull fail', remote, type(e).__name__, e, flush=True)

print('state', shim('get-state').stdout.strip(), flush=True)
print('DONE', flush=True)
