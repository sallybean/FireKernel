#!/usr/bin/env python3
"""Minimal adb CLI shim backed by adb_shell TCP, for GhostLock's root.sh.

Supports: version, devices, get-state, get-serialno, connect, disconnect, push,
reboot, shell [-t] CMD, and streaming 'tail -f' inside shell commands.
"""
import base64
import hashlib
import os
import re
import shlex
import signal
import sys
import time

from adb_shell.adb_device import AdbDeviceTcp
from adb_shell.auth.sign_cryptography import CryptographySigner

IP = os.environ.get('SHIM_ADB_IP', '192.168.1.50')
PORT = int(os.environ.get('SHIM_ADB_PORT', '5555'))
SERIAL = f'{IP}:{PORT}'
KEY = os.path.expanduser('~/.android/adbkey')


def connect(short=False):
    d = AdbDeviceTcp(IP, PORT, default_transport_timeout_s=6.0 if short else 15.0)
    ok = d.connect(rsa_keys=[CryptographySigner(KEY)], auth_timeout_s=8.0 if short else 20.0,
                   read_timeout_s=8.0 if short else 20.0)
    return d if ok else None


def _timeout_for(cmd):
    if 'pm install' in cmd or 'pm uninstall' in cmd:
        return 300.0
    if 'base64 -d' in cmd or 'cat p*' in cmd or 'cat /data/local/tmp' in cmd:
        return 180.0
    return 60.0


def stream_tail(log_path):
    """Emulate `tail -f -n +1 LOG` by polling the remote file until killed."""
    running = True

    def stop(_sig, _frm):
        nonlocal running
        running = False

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    dev = None
    pos = 0
    while running:
        try:
            if dev is None:
                dev = connect(short=True)
                if dev is None:
                    time.sleep(0.5)
                    continue
            out = dev.shell(f'wc -c < {log_path} 2>/dev/null || echo 0', read_timeout_s=10.0, timeout_s=20.0)
            size = int((out or '0').strip().splitlines()[-1] or '0')
            if size > pos:
                chunk = dev.shell(f'tail -c +{pos + 1} {log_path} 2>/dev/null', read_timeout_s=15.0, timeout_s=25.0)
                if chunk:
                    sys.stdout.write(chunk)
                    sys.stdout.flush()
                    pos += len(chunk.encode('utf-8', 'replace'))
            elif size < pos:
                pos = size
        except Exception:
            try:
                if dev is not None:
                    dev.close()
            except Exception:
                pass
            dev = None
            time.sleep(0.5)
        time.sleep(0.4)
    try:
        if dev is not None:
            dev.close()
    except Exception:
        pass


def main():
    args = sys.argv[1:]
    if not args:
        print('adb shim: missing command', file=sys.stderr)
        return 1
    cmd = args[0]
    rest = args[1:]

    if cmd == 'version':
        print('Android Debug Bridge version 1.0.41 (shim)')
        return 0

    if cmd == 'devices':
        print('List of devices attached')
        try:
            d = connect(short=True)
            if d is not None:
                print(f'{SERIAL}\tdevice')
                d.close()
        except Exception:
            pass
        return 0

    if cmd == 'connect':
        try:
            d = connect(short=True)
            if d is not None:
                d.close()
                print(f'connected to {SERIAL}')
                return 0
        except Exception as e:
            print(f'failed to connect to {SERIAL}: {e}')
            return 1
        print(f'failed to connect to {SERIAL}')
        return 1

    if cmd == 'disconnect':
        print(f'disconnected {SERIAL}')
        return 0

    if cmd == 'get-state':
        try:
            d = connect(short=True)
            if d is not None:
                d.close()
                print('device')
                return 0
        except Exception:
            pass
        print('error: device offline', file=sys.stderr)
        return 1

    if cmd == 'get-serialno':
        try:
            d = connect(short=True)
            if d is not None:
                d.close()
                print(SERIAL)
                return 0
        except Exception:
            pass
        print('unknown')
        return 1

    if cmd == 'reboot':
        try:
            d = connect()
            if d is not None:
                try:
                    d.shell('reboot', read_timeout_s=3.0, timeout_s=5.0)
                except Exception:
                    pass
                try:
                    d.close()
                except Exception:
                    pass
        except Exception:
            pass
        print('rebooting')
        return 0

    if cmd == 'push':
        if len(rest) < 2:
            print('push: need local and remote', file=sys.stderr)
            return 1
        local, remote = rest[0], rest[1]
        try:
            data = open(local, 'rb').read()
            want = hashlib.md5(data).hexdigest()
            remote_q = shlex.quote(remote)
            tmp_q = shlex.quote(remote + '.shim.b64')
            parent_q = shlex.quote(os.path.dirname(remote) or '/')
            d = connect()
            if d is None:
                print('push: no device', file=sys.stderr)
                return 1

            def sh(command, t=60.0):
                return d.shell(command, transport_timeout_s=t, read_timeout_s=min(t, 60.0), timeout_s=t + 30.0) or ''

            sh(f'mkdir -p {parent_q} && rm -f {tmp_q}')
            b64 = base64.b64encode(data).decode('ascii')
            for i in range(0, len(b64), 40000):
                part = b64[i:i + 40000]
                sh(f"printf '%s' '{part}' >> {tmp_q}")
            out = sh(f'base64 -d {tmp_q} > {remote_q} && rm -f {tmp_q} && md5sum {remote_q}', 180.0)
            mode = '755' if os.access(local, os.X_OK) else '644'
            sh(f'chmod {mode} {remote_q}')
            got = out.strip().split()[0] if out.strip() else ''
            d.close()
            if got != want:
                print(f'push failed: md5 mismatch local={want} remote={got}', file=sys.stderr)
                return 1
            print(f'{local}: 1 file pushed.')
            return 0
        except Exception as e:
            print(f'push failed: {type(e).__name__}: {e}', file=sys.stderr)
            return 1

    if cmd == 'shell':
        # drop -t / -n flags
        while rest and rest[0].startswith('-'):
            rest = rest[1:]
        command = ' '.join(rest)
        m = re.match(r"^\s*sleep\s+(\d+)\s*;\s*tail\s+-f\s+-n\s+\+1\s+(\S+)\s*$", command)
        if m:
            time.sleep(int(m.group(1)))
            stream_tail(m.group(2))
            return 0
        t = _timeout_for(command)
        try:
            d = connect()
            if d is None:
                print('error: device offline', file=sys.stderr)
                return 1
            out = d.shell(command, transport_timeout_s=t, read_timeout_s=min(t, 60.0), timeout_s=t + 30.0)
            if out:
                sys.stdout.write(out)
                if not out.endswith('\n'):
                    sys.stdout.write('\n')
                sys.stdout.flush()
            d.close()
            return 0
        except Exception as e:
            print(f'shell error: {type(e).__name__}: {e}', file=sys.stderr)
            return 1

    print(f'adb shim: unsupported command {cmd}', file=sys.stderr)
    return 1


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
