"""Reconciled Fire OS 6 safe debloat batch for AFTMM/mantis (6.2.6.8).

Disables one package at a time, verifies each via `pm list packages -d`, and
appends every successfully disabled package to backup/disabled_by_me.txt so
restore.sh can put it back. Packages Fire OS refuses are reported, not recorded.
"""
import os
import sys
import time

from adb_shell.adb_device import AdbDeviceTcp
from adb_shell.auth.sign_cryptography import CryptographySigner

ROOT = os.environ.get('FIRE_TV_ROOT') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IP = os.environ.get('FIRE_TV_IP', '192.168.1.50')
PORT = int(os.environ.get('FIRE_TV_PORT', '5555'))
KEY = os.path.expanduser('~/.android/adbkey')
STATE = os.environ.get('FIRE_TV_STATE', f'{ROOT}/backup/disabled_by_me.txt')
OUT = f'{ROOT}/logs'
LAUNCHER = 'com.gathin.tvhome/.MainActivity'

# dumbtv fireos6/packages.txt (tested on mantis 6.7.1.1) — ads, tracking,
# telemetry, experiments, setup helpers and stubs. Never-disable conflicts and
# protected packages excluded (protected ones go through PROBE below).
SAFE = [
    # ads / promos / shopping
    'com.amazon.shoptv.client',
    'com.amznfuse.operatorredirection',
    # tracking / content rows
    'com.amazon.hedwig',
    # telemetry
    'com.amazon.tv.fw.metrics',
    'com.amazon.wirelessmetrics.service',
    'com.amazon.dp.logger',
    'com.amazon.logan',
    'com.amazon.ceviche',
    'com.amazon.connectivitydiag',
    'com.amazon.wifilocker',
    # experiments
    'com.amazon.ale',
    'com.amazon.katoch',
    # setup helpers
    'com.amazon.whisperjoin.wss.wifiprovisioner',
    # demos / stubs / tutorials
    'com.amazon.tmm.tutorial',
    'com.amazon.tv.releasenotes',
    'com.mediatek.atci.service',
    'com.android.carrierconfig',
    # cleanroot mantis profile additions (telemetry, ads, notices, bloat)
    'com.amazon.client.metrics.api',
    'com.amazon.metrics.api',
    'com.amazon.kso.blackbird',
    'com.amazon.device.sale.service',
    'com.amazon.ods.kindleconnect',
    'com.amazon.uxnotification',
    'com.amazon.providers.contentsupport',
]

# Known protected on Fire OS 6 per dumbtv; probed read-only-ish (attempt is a
# no-op SecurityException) to document whether 6.2.6.8 enforces the same list.
PROBE = [
    'com.amazon.client.metrics',
    'com.amazon.device.metrics',
    'com.amazon.device.logmanager',
    'com.amazon.device.crashmanager',
]

dev = None


def connect():
    last = None
    for a in range(5):
        try:
            d = AdbDeviceTcp(IP, PORT, default_transport_timeout_s=15.0)
            if d.connect(rsa_keys=[CryptographySigner(KEY)], auth_timeout_s=20.0, read_timeout_s=20.0):
                return d
        except Exception as e:
            last = e
            print('conn fail', a, type(e).__name__, e, flush=True)
        time.sleep(2)
    raise SystemExit(f'adb connect failed: {last}')


def ensure():
    global dev
    if dev is None:
        dev = connect()
    return dev


def drop():
    global dev
    try:
        if dev is not None:
            dev.close()
    except Exception:
        pass
    dev = None


def run(cmd, t=30.0, retries=2):
    err = None
    for a in range(retries):
        try:
            out = ensure().shell(cmd, read_timeout_s=t, timeout_s=t + 20.0)
            if isinstance(out, bytes):
                out = out.decode('utf-8', 'replace')
            return out
        except Exception as e:
            err = e
            print(f'  run error (attempt {a + 1}/{retries}): {type(e).__name__}: {e}', flush=True)
            drop()
            time.sleep(1.5)
    raise RuntimeError(f'command failed after {retries} attempts: {cmd[:80]}...: {err}')


def disabled_set():
    out = run('pm list packages -d')
    pkgs = set()
    for line in out.splitlines():
        line = line.strip()
        if line.startswith('package:'):
            pkgs.add(line[len('package:'):])
    return pkgs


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


def shot(name):
    try:
        run('screencap -p /data/local/tmp/shot.png && chmod 666 /data/local/tmp/shot.png')
        p = os.path.join(OUT, name)
        ensure().pull('/data/local/tmp/shot.png', p)
        print('shot:', p, os.path.getsize(p), flush=True)
    except Exception as e:
        print('shot failed', name, type(e).__name__, e, flush=True)


def disable_pkg(pkg):
    """Returns ('disabled'|'already'|'refused'|'unknown', detail)."""
    before = disabled_set()
    if pkg in before:
        record(pkg)
        return 'already', 'already disabled'
    out = run(f'pm disable-user --user 0 {pkg}', t=30.0, retries=2)
    detail = ' '.join(out.strip().split())[:200]
    after = disabled_set()
    if pkg in after:
        record(pkg)
        return 'disabled', detail
    if 'SecurityException' in out or 'Cannot disable' in out or 'protected package' in out:
        return 'refused', detail
    return 'unknown', detail


def main():
    print('== wake', flush=True)
    run('input keyevent KEYCODE_WAKEUP')
    start_disabled = disabled_set()
    print('disabled before:', sorted(start_disabled), flush=True)

    results = {'disabled': [], 'already': [], 'refused': [], 'unknown': []}
    print('== safe batch', flush=True)
    for pkg in SAFE:
        try:
            status, detail = disable_pkg(pkg)
        except Exception as e:
            status, detail = 'unknown', f'{type(e).__name__}: {e}'
            drop()
        results[status].append(pkg)
        print(f'  [{status:8}] {pkg}  {detail}', flush=True)

    print('== protected probe', flush=True)
    probe_results = {}
    for pkg in PROBE:
        try:
            status, detail = disable_pkg(pkg)
        except Exception as e:
            status, detail = 'unknown', f'{type(e).__name__}: {e}'
            drop()
        probe_results[pkg] = (status, detail)
        print(f'  [{status:8}] {pkg}  {detail}', flush=True)

    end_disabled = disabled_set()
    print('== disabled now ({}) =='.format(len(end_disabled)), flush=True)
    for p in sorted(end_disabled):
        print('  ' + p, flush=True)
    print('== state file ==', flush=True)
    print('\n'.join(read_state()), flush=True)

    print('== summary ==', flush=True)
    for k, v in results.items():
        print(f'{k}: {len(v)}', flush=True)

    print('== launcher sanity ==', flush=True)
    print('grant:', run('pm grant com.gathin.tvhome android.permission.WRITE_SECURE_SETTINGS; echo rc=$?').strip(), flush=True)
    print('a11y setting:', repr(run('settings get secure enabled_accessibility_services').strip()), flush=True)
    print('a11y enabled:', repr(run('settings get secure accessibility_enabled').strip()), flush=True)
    print('a11y dump:\n' + run("dumpsys accessibility | grep -E 'gathin|HomeRedirect|Bound services|Enabled services' | head -8").strip(), flush=True)
    print(run('am start -n ' + LAUNCHER).strip(), flush=True)
    time.sleep(3.0)
    print('focus:', run('dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -3').strip(), flush=True)
    shot('after_debloat_launcher.png')

    print('== HOME key test ==', flush=True)
    run('logcat -c')
    run('input keyevent KEYCODE_HOME')
    time.sleep(2.5)
    print('focus after HOME:', run('dumpsys window | grep -E "mCurrentFocus" | head -2').strip(), flush=True)
    print(run("logcat -d -v time -t 300 | grep -iE 'HomeRedirect|Activity start request|gathin' | tail -12").strip(), flush=True)
    shot('after_debloat_home.png')
    drop()
    print('== done', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
