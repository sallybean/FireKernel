#!/usr/bin/env python3
"""Re-enable every Fire TV package disabled through this workspace.

State lives in backup/disabled_by_me.txt (one package per line). Whatever
gets disabled later must be appended there so this script can put it back.
Use --all-baseline to also re-enable packages that were already disabled
in the original backup snapshot.
"""
import argparse
import os
import re
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PKG_RE = re.compile(r'^[A-Za-z0-9_]+(\.[A-Za-z0-9_]+)*$')


def read_pkg_list(path):
    if not os.path.exists(path):
        return []
    out = []
    with open(path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            if line.startswith('package:'):
                line = line[len('package:'):]
            if PKG_RE.match(line) and line not in out:
                out.append(line)
    return out


def parse_disabled(text):
    disabled = set()
    for line in text.splitlines():
        line = line.strip()
        if line.startswith('package:'):
            disabled.add(line[len('package:'):])
    return disabled


def main():
    ap = argparse.ArgumentParser(description='Re-enable Fire TV packages disabled by this workspace.')
    ap.add_argument('--ip', default=os.environ.get('FIRE_TV_IP', '192.168.1.50'))
    ap.add_argument('--port', type=int, default=int(os.environ.get('FIRE_TV_PORT', '5555')))
    ap.add_argument('--state', default=os.path.join(BASE_DIR, 'backup', 'disabled_by_me.txt'))
    ap.add_argument('--baseline', default=os.path.join(BASE_DIR, 'backup', 'packages_disabled.baseline.txt'))
    ap.add_argument('--all-baseline', action='store_true', help='also re-enable packages that were disabled before the backup')
    ap.add_argument('--dry-run', action='store_true', help='print what would be re-enabled, change nothing')
    ap.add_argument('--key', default=os.path.expanduser('~/.android/adbkey'))
    args = ap.parse_args()

    targets = read_pkg_list(args.state)
    if args.all_baseline:
        for p in read_pkg_list(args.baseline):
            if p not in targets:
                targets.append(p)

    if not targets:
        print('Nothing to restore: disabled_by_me.txt is empty.')
        return 0

    from adb_shell.adb_device import AdbDeviceTcp
    from adb_shell.auth.sign_cryptography import CryptographySigner

    dev = AdbDeviceTcp(args.ip, args.port, default_transport_timeout_s=5.0)
    ok = dev.connect(rsa_keys=[CryptographySigner(args.key)], auth_timeout_s=30.0, read_timeout_s=15.0)
    if not ok:
        print(f'ERROR: could not connect to {args.ip}:{args.port}', file=sys.stderr)
        return 1

    def shell(cmd):
        out = dev.shell(cmd, read_timeout_s=30.0, timeout_s=60.0)
        return out.decode('utf-8', 'replace') if isinstance(out, bytes) else out

    before = parse_disabled(shell('pm list packages -d'))
    print(f'Targets: {len(targets)} package(s)')
    failures = []
    for pkg in targets:
        if args.dry_run:
            state = 'disabled' if pkg in before else 'already enabled/absent'
            print(f'[dry-run] would run: pm enable --user 0 {pkg}   (currently: {state})')
            continue
        if pkg not in before:
            print(f'[skip] {pkg}: not currently disabled')
            continue
        out = shell(f'pm enable --user 0 {pkg}').strip()
        print(f'[enable] {pkg}: {out or "(no output)"}')

    if args.dry_run:
        dev.close()
        return 0

    after = parse_disabled(shell('pm list packages -d'))
    for pkg in targets:
        if pkg in after:
            failures.append(pkg)
            print(f'[fail] {pkg}: still disabled')
        else:
            print(f'[ok]   {pkg}: enabled')

    dev.close()
    if failures:
        print(f'ERROR: {len(failures)} package(s) could not be re-enabled: {", ".join(failures)}', file=sys.stderr)
        return 2
    print('Restore complete: every listed package is enabled.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
