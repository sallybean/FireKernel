#!/usr/bin/env python3
"""Offline fake adb for dry-running GhostLock root.sh end-to-end without a device.

State lives in $FAKE_ADB_DIR (default /tmp/fake_adb). Simulates: reboot -> offline ->
boot, stage/push/tar/find, exploit run log with [ota] done [ROOT] [exec] exited status=N.
"""
import os
import shlex
import shutil
import sys
import tarfile
import tempfile
import time

STATE = os.environ.get('FAKE_ADB_DIR', os.path.join(tempfile.gettempdir(), 'fake_adb'))
REMOTE = os.path.join(STATE, 'data/local/tmp/gl')
LOG = os.path.join(REMOTE, 'run.log')
MODE = os.environ.get('FAKE_ADB_MODE', 'ok')  # ok | one-fail-then-ok | fail | timeout
BOOTFLAG = os.path.join(STATE, '.offline')


def ensure():
    os.makedirs(REMOTE, exist_ok=True)


def offline():
    """True while the fake device is still booting; decrements a 3-poll countdown."""
    if not os.path.exists(BOOTFLAG):
        return False
    try:
        left = int(open(BOOTFLAG).read().strip() or '0')
    except ValueError:
        left = 0
    if left <= 0:
        os.remove(BOOTFLAG)
        return False
    with open(BOOTFLAG, 'w') as f:
        f.write(str(left - 1))
    return True


def shell(cmd):
    ensure()
    c = cmd.strip()
    if c == 'reboot':
        os.makedirs(STATE, exist_ok=True)
        open(BOOTFLAG, 'w').write('3')
        return ''
    if 'sleep 1; tail -f -n +1' in c:
        # emulate tail -f by printing current log and returning
        m = c.rsplit(' ', 1)[-1]
        p = m if m.startswith('/') else LOG
        return open(p).read() if os.path.exists(p) else ''
    if 'nohup ./ghostlock_root' in c:
        open(LOG, 'w').close()
        with open(LOG, 'a') as f:
            f.write('[i] ghostlock starting\n[ota] pm disable-user com.amazon.device.software.ota ok\n'
                    '[ota] pm clear com.amazon.device.software.ota ok\n[ota] pm disable com.amazon.device.software.ota.override ok\n'
                    '[ota] done\nROOT] uid=0 daemon\n[exec] running /data/local/tmp/gl/post_root.sh as uid=0\n'
                    '[post] DONE rc=0\n[exec] /data/local/tmp/gl/post_root.sh exited status=0\n')
        return ''
    if c.startswith('{ if '):
        if not os.path.exists(LOG):
            return 'running\n'
        t = open(LOG).read()
        if 'exited status=' in t:
            return 'exited\n'
        if 'ota] done' in t:
            return 'ready\n'
        if 'ROOT] uid=0 daemon' in t:
            return 'rooted\n'
        if 'preloaded read slot failed' in t or 'holding reclaim' in t:
            return 'failed\n'
        return 'running\n'
    if "grep -a 'exited status='" in c:
        if os.path.exists(LOG):
            for line in open(LOG):
                if 'exited status=' in line:
                    if "sed 's/.*status=//'" in c:
                        return line.rsplit('status=', 1)[1].strip() + '\n'
                    return line
        return ''
    if c.startswith('cd ') and '{ tar xf' in c:
        base = c.split("tar xf '")[1].split("'")[0]
        try:
            with tarfile.open(os.path.join(REMOTE, base)) as tf:
                tf.extractall(REMOTE)
        except Exception as e:
            return f'tar error {e}'
        return ''
    if c.startswith('find ') and '*.sh' in c:
        sh = sorted(f for f in os.listdir(REMOTE) if f.endswith('.sh'))
        return (REMOTE + '/' + sh[0] + '\n') if sh else ''
    if c.startswith('rm -rf '):
        for tok in c.split(';')[0].split()[2:]:
            p = tok if tok.startswith('/') else os.path.join(STATE, tok.lstrip('./'))
            p = p.replace('/data/local/tmp/', STATE + '/data/local/tmp/', 1)
            shutil.rmtree(p, ignore_errors=True)
        return ''
    if c.startswith('mkdir -p '):
        p = c.split()[-1].replace('/data/local/tmp/', STATE + '/data/local/tmp/', 1)
        os.makedirs(p, exist_ok=True)
        return ''
    if c.startswith('chmod'):
        return ''
    if c.startswith('echo '):
        return c[5:].strip() + '\n'
    return ''


def main():
    a = sys.argv[1:]
    if not a:
        return 1
    cmd, rest = a[0], a[1:]
    ensure()
    if cmd == 'version':
        print('Android Debug Bridge version 1.0.41 (fake)')
    elif cmd == 'devices':
        print('List of devices attached')
        if not offline():
            print('fake:5555\tdevice')
    elif cmd == 'connect':
        if MODE == 'one-fail-then-ok' and not os.path.exists(os.path.join(STATE, '.once')):
            open(os.path.join(STATE, '.once'), 'w').close()
            print('failed to connect')
            return 1
        print('connected to fake:5555')
    elif cmd == 'disconnect':
        print('disconnected')
    elif cmd == 'get-state':
        if offline():
            print('error: device offline', file=sys.stderr)
            return 1
        print('device')
    elif cmd == 'get-serialno':
        print('fake:5555')
    elif cmd == 'reboot':
        open(BOOTFLAG, 'w').write('3')
    elif cmd == 'push':
        src, dst = rest[0], rest[1]
        p = dst.replace('/data/local/tmp/', STATE + '/data/local/tmp/', 1)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        shutil.copyfile(src, p)
        print(f'{src}: 1 file pushed.')
    elif cmd == 'shell':
        while rest and rest[0].startswith('-'):
            rest = rest[1:]
        c = ' '.join(rest)
        if 'sleep 1; tail -f' in c:
            # tail -f blocks until exploit log exists & root.sh kills it; emulate blocking-ish
            time.sleep(0.2)
            out = shell(c)
            sys.stdout.write(out)
            sys.stdout.flush()
            return 0
        if 'getprop sys.boot_completed' in c:
            if not offline():
                print('1')
            return 0
        if 'nohup ./ghostlock_root' in c:
            shell(c)
            return 0
        if 'svc wifi disable' in c:
            return 0
        time.sleep(0.15)
        out = shell(c)
        sys.stdout.write(out)
        return 0
    else:
        print('fake adb: unsupported ' + cmd, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
