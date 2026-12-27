"""Fire TV debloat batch 2 for AFTMM/mantis (6.2.6.8) — approved categories only:
Streaming Services, Voice Assistant, Update Services.

Casting is NOT touched. Every disabled package is appended to
backup/disabled_by_me.txt so restore.sh can put it back; refused packages are
reported, never recorded. One pm call per shell invocation.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base

STATE = os.environ.get('FIRE_TV_STATE', f'{ROOT}/backup/disabled_by_me.txt')
OUT = f'{ROOT}/logs'

STREAMING = [
    'com.amazon.avod',
    'com.amazon.bueller.music',
    'com.amazon.bueller.photos',
    'com.amazon.aria',
    'com.amazon.avls.experience',
    'com.aot.filelinked',
    'com.esaba.downloader',
]

VOICE = [
    'com.amazon.alexa.externalmediaplayer.fireos',
    'com.amazon.avl.ftv',
    'com.amazon.alexashopping',
]

UPDATE = [
    'com.amazon.device.software.ota',
    'com.amazon.device.software.ota.override',
    'com.amazon.device.rdmapplication',
    'com.amazon.tv.forcedotaupdater.v2',
    'com.amazon.tv.easyupgrade',
    'com.amazon.dcp',
    'com.amazon.device.bluetoothdfu',
]

# Left enabled on purpose: com.amazon.connectivitycontroller is Bluetooth/remote
# connectivity (remote battery level, IR fallback, BT link state), not an update
# service; casting packages untouched per operator approval scope.


def rlong(cmd, secs=60.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    return out.decode('utf-8', 'replace') if isinstance(out, bytes) else out


def run(cmd, t=30.0, retries=2):
    err = None
    for a in range(retries):
        try:
            return rlong(cmd, t)
        except Exception as e:
            err = e
            print(f'  run error (attempt {a + 1}/{retries}): {type(e).__name__}: {e}', flush=True)
            base.drop()
            time.sleep(1.5)
    raise RuntimeError(f'command failed after {retries} attempts: {cmd[:80]}...: {err}')


def pkg_set(args):
    out = run('pm list packages ' + args, 40.0)
    return {l[8:].strip() for l in out.splitlines() if l.startswith('package:')}


def read_state():
    if not os.path.exists(STATE):
        return []
    with open(STATE, 'r', encoding='utf-8') as f:
        return [l.strip() for l in f if l.strip() and not l.strip().startswith('#')]


def record(pkg):
    cur = read_state()
    if pkg in cur:
        return
    with open(STATE, 'a', encoding='utf-8') as f:
        f.write(pkg + '\n')
        f.flush()
        os.fsync(f.fileno())


def disable_pkg(pkg):
    """Returns (status, detail) where status in disabled|already|absent|refused|unknown."""
    installed = pkg_set('')
    if pkg not in installed:
        return 'absent', 'not installed'
    before = pkg_set('-d')
    if pkg in before:
        record(pkg)
        return 'already', 'already disabled'
    out = run(f'pm disable-user --user 0 {pkg}', 30.0, retries=2)
    detail = ' '.join(out.strip().split())[:220]
    after = pkg_set('-d')
    if pkg in after:
        record(pkg)
        return 'disabled', detail
    if 'SecurityException' in out or 'Cannot disable' in out or 'protected package' in out:
        return 'refused', detail
    return 'unknown', detail


def main():
    print('== wake', flush=True)
    run('input keyevent KEYCODE_WAKEUP', 15.0)
    start_disabled = pkg_set('-d')
    print('disabled before:', len(start_disabled), flush=True)

    groups = [('STREAMING', STREAMING), ('VOICE', VOICE), ('UPDATE', UPDATE)]
    results = {k: [] for k in ('disabled', 'already', 'absent', 'refused', 'unknown')}
    for label, pkgs in groups:
        print(f'== {label} ==', flush=True)
        for pkg in pkgs:
            try:
                status, detail = disable_pkg(pkg)
            except Exception as e:
                status, detail = 'unknown', f'{type(e).__name__}: {e}'
                base.drop()
            results[status].append(pkg)
            print(f'  [{status:8}] {pkg}  {detail}', flush=True)

    end_disabled = pkg_set('-d')
    print(f'== disabled now ({len(end_disabled)}) ==', flush=True)
    for p in sorted(end_disabled):
        print('  ' + p, flush=True)
    print('== state file ({} pkgs) =='.format(len(read_state())), flush=True)
    print('\n'.join(read_state()), flush=True)
    print('== summary ==', flush=True)
    for k, v in results.items():
        print(f'{k}: {len(v)}  {v}', flush=True)
    print('== post checks ==', flush=True)
    print('wifi:', run('ip addr show wlan0 | grep "inet "', 15.0).strip(), flush=True)
    print('default net:', run('dumpsys connectivity | grep -E "Active default network" | head -1', 20.0).strip(), flush=True)
    print('focus:', run('dumpsys window | grep -E "mCurrentFocus" | head -1', 40.0).strip(), flush=True)
    print('a11y:', repr(run('settings get secure enabled_accessibility_services; settings get secure accessibility_enabled', 15.0).strip()), flush=True)
    try:
        base.shot('after_debloat_batch2.png')
    except Exception as e:
        print('shot failed', type(e).__name__, e, flush=True)
    base.drop()
    print('== done', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
