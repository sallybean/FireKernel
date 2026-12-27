#!/usr/bin/env python3
"""reproduce.py — one-command runner for the Fire TV (mantis / AFTMM, Fire OS 6.7.1.1) bundle.

Walks the same phases that were executed by hand, in the same order:

    preflight  ->  snapshot  ->  debloat1  ->  debloat2  ->  altvos  ->  root  ->  dns  ->  verify

Read-only phases:            preflight, verify  (and every phase under --dry-run)
Mutating phases:             snapshot, debloat1, debloat2, altvos, root, dns

Safety rails encoded here:
  * packages are only ever disabled (`pm disable-user --user 0`), never uninstalled;
  * every disabled package is recorded by the job in backup/disabled_by_me.txt before the
    next one is touched, and restore.sh re-enables everything from that file;
  * batch 2 (streaming except YouTube, voice assistant, update services) runs only with
    --approve-batch2; YouTube is re-enabled if a batch-2 run disabled it, and casting is
    never touched;
  * the device is never flashed, downgraded, or rebooted by this script; root is
    GhostLock 4.4 in-memory only;
  * no AdGuard TV, no third-party ad-block app, no further package batch.

Usage:
    ./.venv/bin/python reproduce.py --ip 192.168.1.50                 # full run
    ./.venv/bin/python reproduce.py --ip 192.168.1.50 --dry-run       # show plan, change nothing
    ./.venv/bin/python reproduce.py --ip 192.168.1.50 --only verify
    ./.venv/bin/python reproduce.py --ip 192.168.1.50 --skip-root
    ./.venv/bin/python reproduce.py --ip 192.168.1.50 --only dns --vpn-wait 120

Exit codes: 0 ok, 2 usage, 3 dependencies missing, 4 device unreachable / preflight failed,
            5 a phase failed, 6 final verification failed, 7 approval required (batch 2).
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(os.environ.get('FIRE_TV_ROOT') or Path(__file__).resolve().parent)

PHASES = ['preflight', 'snapshot', 'debloat1', 'debloat2', 'altvos', 'root', 'dns', 'verify']
MUTATING = {'snapshot', 'debloat1', 'debloat2', 'altvos', 'root', 'dns'}

# ---------------------------------------------------------------------------
# Package sets (mirror jobs/debloat_batch1.py, jobs/debloat_batch2.py, root/post_root.sh)
# ---------------------------------------------------------------------------
BATCH1 = [
    'com.amazon.shoptv.client', 'com.amznfuse.operatorredirection', 'com.amazon.hedwig',
    'com.amazon.tv.fw.metrics', 'com.amazon.wirelessmetrics.service', 'com.amazon.dp.logger',
    'com.amazon.logan', 'com.amazon.ceviche', 'com.amazon.connectivitydiag', 'com.amazon.wifilocker',
    'com.amazon.ale', 'com.amazon.katoch', 'com.amazon.whisperjoin.wss.wifiprovisioner',
    'com.amazon.tmm.tutorial', 'com.amazon.tv.releasenotes', 'com.mediatek.atci.service',
    'com.android.carrierconfig', 'com.amazon.client.metrics.api', 'com.amazon.metrics.api',
    'com.amazon.kso.blackbird', 'com.amazon.device.sale.service', 'com.amazon.ods.kindleconnect',
    'com.amazon.uxnotification', 'com.amazon.providers.contentsupport',
    'com.amazon.client.metrics', 'com.amazon.device.metrics', 'com.amazon.device.logmanager',
    'com.amazon.device.crashmanager',
]
BATCH2_STREAMING = [
    'com.amazon.avod', 'com.amazon.bueller.music', 'com.amazon.bueller.photos', 'com.amazon.aria',
    'com.amazon.avls.experience', 'com.aot.filelinked', 'com.esaba.downloader',
]
BATCH2_VOICE = ['com.amazon.alexa.externalmediaplayer.fireos', 'com.amazon.avl.ftv', 'com.amazon.alexashopping']
BATCH2_UPDATE = [
    'com.amazon.device.software.ota', 'com.amazon.device.software.ota.override',
    'com.amazon.device.rdmapplication', 'com.amazon.tv.forcedotaupdater.v2',
    'com.amazon.tv.easyupgrade', 'com.amazon.dcp', 'com.amazon.device.bluetoothdfu',
]
BATCH2 = BATCH2_STREAMING + BATCH2_VOICE + BATCH2_UPDATE
YOUTUBE = 'com.amazon.firetv.youtube'
# Batch-2 targets Fire OS refuses from the shell (the first three need root; alexashopping is absent on 6.7.1.1).
BATCH2_MAY_STAY_ENABLED = {
    'com.amazon.device.software.ota', 'com.amazon.device.software.ota.override',
    'com.amazon.device.rdmapplication', 'com.amazon.alexashopping',
}
ROOT_PACKAGES = ['com.amazon.device.software.ota', 'com.amazon.device.software.ota.override', 'com.amazon.firehomestarter']
HOME_ACTIVITY = 'com.altvos/.LauncherActivity'
DNS_PKG = 'com.altvos.dnsshield'
DEFAULT_ALT_VOS_APK = 'refs/altVOS/app/build/outputs/apk/debug/altVOS-armeabi-v7a-0.5.0-debug.apk'
DEFAULT_DNS_APK = 'apps/dnsshield/build/dns-shield.apk'

KEY = Path(os.path.expanduser('~/.android/adbkey'))


class PhaseError(RuntimeError):
    pass


class ApprovalRequired(RuntimeError):
    pass


# ---------------------------------------------------------------------------
# interpreter + deps
# ---------------------------------------------------------------------------
def reexec_in_venv():
    venv_py = ROOT / '.venv' / 'bin' / 'python'
    if venv_py.exists() and Path(sys.executable).resolve() != venv_py.resolve():
        os.execv(str(venv_py), [str(venv_py), str(Path(__file__).resolve()), *sys.argv[1:]])


def require_adb_shell():
    try:
        import adb_shell  # noqa: F401
    except Exception as exc:  # pragma: no cover
        raise SystemExit(
            f'exit 3: adb_shell is not importable in {sys.executable} ({exc}).\n'
            f'  python3 -m venv {ROOT}/.venv && {ROOT}/.venv/bin/pip install -r {ROOT}/requirements.txt'
        )


# ---------------------------------------------------------------------------
# tiny adb_shell wrapper
# ---------------------------------------------------------------------------
class Dev:
    def __init__(self, ip, port):
        self.ip, self.port, self.d = ip, port, None

    def connect(self, attempts=6, delay=2.0):
        from adb_shell.adb_device import AdbDeviceTcp
        from adb_shell.auth.sign_cryptography import CryptographySigner
        last = None
        for _ in range(attempts):
            try:
                d = AdbDeviceTcp(self.ip, self.port, default_transport_timeout_s=15.0)
                if d.connect(rsa_keys=[CryptographySigner(str(KEY))], auth_timeout_s=20.0, read_timeout_s=20.0):
                    self.d = d
                    return self
            except Exception as exc:
                last = exc
            time.sleep(delay)
        raise PhaseError(f'adb connect to {self.ip}:{self.port} failed: {type(last).__name__}: {last}')

    def close(self):
        try:
            if self.d is not None:
                self.d.close()
        except Exception:
            pass
        self.d = None

    def shell(self, cmd, t=30.0):
        if self.d is None:
            self.connect()
        out = self.d.shell(cmd, read_timeout_s=t, timeout_s=t + 20.0)
        return out.decode('utf-8', 'replace') if isinstance(out, bytes) else (out or '')

    def try_shell(self, cmd, t=30.0, retries=3):
        last = None
        for _ in range(retries):
            try:
                return self.shell(cmd, t)
            except Exception as exc:
                last = exc
                self.close()
                time.sleep(2.0)
        raise PhaseError(f'shell failed: {cmd[:70]}...: {type(last).__name__}: {last}')


# ---------------------------------------------------------------------------
# device probes
# ---------------------------------------------------------------------------
def disabled_set(dev):
    return {l[8:].strip() for l in dev.try_shell('pm list packages -d').splitlines() if l.startswith('package:')}


def enabled_set(dev):
    return {l[8:].strip() for l in dev.try_shell('pm list packages -e').splitlines() if l.startswith('package:')}


def installed_set(dev):
    return {l[8:].strip() for l in dev.try_shell('pm list packages').splitlines() if l.startswith('package:')}


def prop(dev, name):
    return dev.try_shell(f'getprop {name}').strip()


def resolve_home(dev):
    out = dev.try_shell('cmd package resolve-activity --brief -c android.intent.category.HOME -a android.intent.action.MAIN')
    lines = [l.strip() for l in out.splitlines() if l.strip()]
    brief = lines[-1] if lines else ''
    return brief, ('isDefault=true' in out)


def secure_get(dev, key):
    return dev.try_shell(f'settings get secure {key}').strip()


def su_uid0(dev):
    out = dev.try_shell('(/system/xbin/su -c id 2>&1 || su -c id 2>&1 || echo NO_ROOT)')
    return 'uid=0' in out


def vpn_running(dev):
    out = dev.try_shell('dumpsys connectivity | grep -E "NetworkAgentInfo|Transports:" | head -12')
    return ('Transports: VPN' in out) or bool(re.search(r'\[type: VPN', out))


def pkg_version(dev, pkg):
    out = dev.try_shell(f'dumpsys package {pkg} | grep -E "versionCode|versionName" | head -3')
    m_name = re.search(r'versionName=(\S+)', out)
    m_code = re.search(r'versionCode=(\d+)', out)
    return (m_name.group(1) if m_name else None), (int(m_code.group(1)) if m_code else None)


# ---------------------------------------------------------------------------
# job plumbing
# ---------------------------------------------------------------------------
class Runner:
    def __init__(self, args):
        self.args = args
        self.state = Path(args.state) if args.state else ROOT / 'backup' / 'disabled_by_me.txt'
        self.backup_dir = Path(args.backup_dir) if args.backup_dir else ROOT / 'backup'
        self.logdir = ROOT / 'logs' / 'reproduce'
        self.dev = Dev(args.ip, args.port)

    def job_env(self):
        env = os.environ.copy()
        env.update({
            'FIRE_TV_ROOT': str(ROOT),
            'FIRE_TV_IP': self.args.ip,
            'FIRE_TV_PORT': str(self.args.port),
            'FIRE_TV_STATE': str(self.state),
            'FIRE_TV_BACKUP': str(self.backup_dir),
            'SHIM_ADB_IP': self.args.ip,
            'SHIM_ADB_PORT': str(self.args.port),
            'ANDROID_SERIAL': f'{self.args.ip}:{self.args.port}',
        })
        return env

    def run_job(self, script, args=(), label=None, timeout=1800):
        cmd = [sys.executable, str(ROOT / 'jobs' / script), *map(str, args)]
        self.logdir.mkdir(parents=True, exist_ok=True)
        logpath = self.logdir / f'{label or Path(script).stem}.out'
        print(f'  $ {" ".join(cmd)}')
        with open(logpath, 'w', encoding='utf-8') as lf:
            p = subprocess.Popen(cmd, cwd=str(ROOT), env=self.job_env(), stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True, bufsize=1)
            try:
                for line in p.stdout:
                    lf.write(line)
                    lf.flush()
                    sys.stdout.write('  | ' + line)
                rc = p.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                p.kill()
                raise PhaseError(f'{script} timed out after {timeout}s (log: {logpath})')
        print(f'  -> {script} rc={rc} (log: {logpath})')
        return rc

    # -- phases ------------------------------------------------------------
    def phase_preflight(self, dry=False):
        dev = self.dev.connect()
        boot = prop(dev, 'sys.boot_completed')
        info = {
            'model': prop(dev, 'ro.product.model'),
            'device': prop(dev, 'ro.product.device'),
            'fire_os_display': prop(dev, 'ro.build.display.id'),
            'incremental': prop(dev, 'ro.build.version.incremental'),
            'android_release': prop(dev, 'ro.build.version.release'),
            'sdk': prop(dev, 'ro.build.version.sdk'),
            'fingerprint': prop(dev, 'ro.build.fingerprint'),
            'boot_completed': boot,
            'su_present': 'uid=0' in dev.try_shell('(/system/xbin/su -c id 2>&1 || echo NO_ROOT)') or bool(
                dev.try_shell('ls /system/xbin/su /system/bin/su 2>/dev/null').strip()),
            'disabled_count': len(disabled_set(dev)),
            'altvos': pkg_version(dev, 'com.altvos'),
            'dns_shield_installed': DNS_PKG in installed_set(dev),
            'home': resolve_home(dev),
            'always_on_vpn_app': secure_get(dev, 'always_on_vpn_app'),
            'always_on_vpn_lockdown': secure_get(dev, 'always_on_vpn_lockdown'),
            'vpn_running': vpn_running(dev),
        }
        print('  device:')
        for k, v in info.items():
            print(f'    {k:24s} {v}')
        print(f'  state file: {self.state} ({self._state_lines()} entries)')
        if boot != '1':
            raise PhaseError(f'device not booted (sys.boot_completed={boot!r})')
        if info['device'] not in ('mantis', 'sheldon', 'sheldonp'):
            print(f"  WARNING: ro.product.device={info['device']!r} is not a GhostLock-4.4-supported Fire TV profile; "
                  f"only mantis-NS6711.5908 was tested for this bundle. Do not run the root phase without --force.")
        if info['device'] == 'mantis' and info['fire_os_display'] != 'NS6711':
            print(f"  WARNING: display id is {info['fire_os_display']!r}, the tested mantis profile is NS6711 / 5908.")
        print('  preflight: OK')
        return info

    def phase_snapshot(self, dry=False):
        if dry:
            print(f'  would run: backup.py {self.args.ip} {self.backup_dir}  (read-only device snapshot; '
                  f'creates {self.state} if missing, never overwrites it)')
            return
        cmd = [sys.executable, str(ROOT / 'backup.py'), self.args.ip, str(self.backup_dir)]
        self.logdir.mkdir(parents=True, exist_ok=True)
        logpath = self.logdir / 'snapshot.out'
        print(f'  $ {" ".join(cmd)}')
        with open(logpath, 'w', encoding='utf-8') as lf:
            p = subprocess.run(cmd, cwd=str(ROOT), env=self.job_env(), stdout=lf, stderr=subprocess.STDOUT, text=True, timeout=600)
        rc = p.returncode
        print(f'  -> backup.py rc={rc} (log: {logpath})')
        if rc != 0:
            raise PhaseError(f'backup.py rc={rc}')
        if not self.state.exists():
            self.state.parent.mkdir(parents=True, exist_ok=True)
            self.state.write_text('')
        print(f'  state file ready: {self.state} ({self._state_lines()} entries)')

    def phase_debloat1(self, dry=False):
        dis = disabled_set(self.dev.connect())
        missing = [p for p in BATCH1 if p not in dis]
        if not missing:
            print(f'  batch 1 already applied ({len(BATCH1)} packages disabled); skipping')
            return
        if dry:
            print(f'  would run: jobs/debloat_batch1.py  — disable {len(missing)} of {len(BATCH1)} packages: '
                  + ', '.join(missing))
            return
        rc = self.run_job('debloat_batch1.py', label='debloat_batch1', timeout=900)
        if rc != 0:
            raise PhaseError(f'debloat_batch1.py rc={rc}')
        self.dev.close()
        dis = disabled_set(self.dev.connect())
        still = [p for p in BATCH1 if p not in dis]
        if still:
            raise PhaseError('batch 1 packages still enabled after job: ' + ', '.join(still))
        self._assert_recorded(BATCH1)
        print(f'  batch 1: {len(BATCH1)} packages disabled and recorded')

    def phase_debloat2(self, dry=False):
        dis = disabled_set(self.dev.connect())
        missing = [p for p in BATCH2 if p not in dis]
        if not missing:
            print(f'  batch 2 already applied ({len(BATCH2)} targets disabled); skipping')
            self._ensure_youtube_enabled(dry)
            return
        if not self.args.approve_batch2:
            raise ApprovalRequired(
                'batch 2 requires explicit approval: re-run with --approve-batch2. '
                'Scope: Streaming Services (YouTube excluded), Voice Assistant, Update Services only. '
                f'Pending: {", ".join(missing)}')
        if dry:
            print(f'  would run: jobs/debloat_batch2.py  — disable {len(missing)} batch-2 targets: ' + ', '.join(missing))
            print('  then: re-enable YouTube if the job disabled it (operator excluded it)')
            return
        rc = self.run_job('debloat_batch2.py', label='debloat_batch2', timeout=900)
        if rc != 0:
            raise PhaseError(f'debloat_batch2.py rc={rc}')
        self._ensure_youtube_enabled(dry=False)
        dis = disabled_set(self.dev.connect())
        inst = installed_set(self.dev)
        leftover = [p for p in BATCH2 if p not in dis and p in inst and p not in BATCH2_MAY_STAY_ENABLED]
        if leftover:
            raise PhaseError('batch 2 packages unexpectedly still enabled: ' + ', '.join(leftover))
        self._assert_recorded([p for p in BATCH2 if p in dis])
        print(f'  batch 2 done: disabled now {len(dis)}; '
              f'refused/absent (expected): {", ".join(sorted(p for p in BATCH2 if p not in dis)) or "none"}')

    def _ensure_youtube_enabled(self, dry):
        dis = disabled_set(self.dev.connect())
        if YOUTUBE not in dis:
            return
        if dry:
            print(f'  would run: jobs/reenable_youtube.py  ({YOUTUBE} is disabled and must stay enabled)')
            return
        rc = self.run_job('reenable_youtube.py', label='reenable_youtube', timeout=300)
        if rc != 0:
            raise PhaseError(f'reenable_youtube.py rc={rc}')
        if YOUTUBE in disabled_set(self.dev.connect()):
            raise PhaseError(f'{YOUTUBE} is still disabled after reenable_youtube.py')

    def phase_altvos(self, dry=False):
        name, code = pkg_version(self.dev.connect(), 'com.altvos')
        if name == '0.5.0' and not self.args.force:
            print(f'  altvOS already installed (versionName={name} versionCode={code}); skipping (use --force to reinstall)')
            return
        apk = Path(self.args.altvos_apk) if self.args.altvos_apk else ROOT / DEFAULT_ALT_VOS_APK
        if not apk.is_absolute():
            apk = ROOT / apk
        if not apk.exists() and not dry:
            raise PhaseError(f'altvOS APK missing: {apk}\n  build it first: see docs/BUILD_AND_RUN.md (patches/altvos + tools/build_altvos.sh)')
        if dry:
            print(f'  would run: jobs/altvos_install_050.py {apk}  (current install: versionName={name} versionCode={code})')
            return
        rc = self.run_job('altvos_install_050.py', (str(apk),), label='altvos_install_050', timeout=900)
        if rc != 0:
            raise PhaseError(f'altvos_install_050.py rc={rc}')
        self.dev.close()
        name, code = pkg_version(self.dev.connect(), 'com.altvos')
        if name != '0.5.0':
            raise PhaseError(f'altvOS versionName after install is {name!r}, expected 0.5.0')
        print(f'  altvOS installed: versionName={name} versionCode={code}')

    def phase_root(self, dry=False):
        gc = ROOT / 'refs' / 'ghostlock44'
        if self.dev.connect() and su_uid0(self.dev):
            print('  root is already live (uid 0); skipping root.sh')
            return
        if dry:
            print(f'  would run: jobs/gl_check.py  (profile gate)')
            print(f'  would run: ROOT_TRIES={self.args.tries} jobs/root_run.py  (sh root.sh post_root.tar {self.args.tries})')
            print('  success criterion: `su -c id` -> uid=0 after the script (root.sh rc is NOT reliable)')
            return
        if not (gc / 'root.sh').exists():
            raise PhaseError(f'GhostLock checkout missing at {gc} — clone GhostLock 4.4 at pin c54a068 (see docs/BUILD_AND_RUN.md)')
        if not (gc / 'build' / 'ghostlock_root').exists():
            raise PhaseError(f'{gc}/build/ghostlock_root missing — build it with `make` (see docs/BUILD_AND_RUN.md)')
        rc = self.run_job('gl_check.py', label='gl_check', timeout=300)
        if rc != 0:
            raise PhaseError(f'gl_check.py rc={rc} (profile gate failed)')
        env_backup = os.environ.get('ROOT_TRIES')
        os.environ['ROOT_TRIES'] = str(self.args.tries)
        try:
            rc = self.run_job('root_run.py', label='root_run', timeout=1800)
        finally:
            if env_backup is None:
                os.environ.pop('ROOT_TRIES', None)
            else:
                os.environ['ROOT_TRIES'] = env_backup
        print(f'  root_run.py rc={rc} (informational only)')
        rooted = False
        for _ in range(30):
            try:
                self.dev.close()
                if su_uid0(self.dev.connect(attempts=1)):
                    rooted = True
                    break
            except Exception:
                pass
            time.sleep(3.0)
        if not rooted:
            raise PhaseError('root not live after root_run.py (su -c id did not return uid=0). '
                             'root.sh rc=1 / "Failed after N attempts" can still leave root live — but this poll '
                             'saw no uid 0. Try again with --only root --tries 5.')
        print('  root live: uid=0')

    def phase_dns(self, dry=False):
        dev = self.dev.connect()
        installed = DNS_PKG in installed_set(dev)
        apk = Path(self.args.dns_apk) if self.args.dns_apk else ROOT / DEFAULT_DNS_APK
        if not apk.is_absolute():
            apk = ROOT / apk
        if dry:
            if not installed:
                print(f'  would run: jobs/dns_install.py {apk}')
            else:
                print(f'  {DNS_PKG} already installed; would set secure always_on_vpn_app/lockdown and expect VPN up')
            print(f'  settings put secure always_on_vpn_app {DNS_PKG}; settings put secure always_on_vpn_lockdown 0')
            return
        if not installed or self.args.force:
            if not apk.exists():
                raise PhaseError(f'DNS Shield APK missing: {apk} (build: apps/dnsshield/build.sh)')
            rc = self.run_job('dns_install.py', (str(apk),), label='dns_install', timeout=600)
            if rc != 0:
                raise PhaseError(f'dns_install.py rc={rc}')
            dev = self.dev.connect()
        dev.try_shell(f'settings put secure always_on_vpn_app {DNS_PKG}')
        dev.try_shell('settings put secure always_on_vpn_lockdown 0')
        if vpn_running(dev):
            print('  DNS Shield VPN is running; always-on VPN set (secure namespace)')
            return
        print('  VPN is not running yet. Launching DNS Shield and waiting for the one-time consent tap on the TV...')
        dev.try_shell(f'am start -W -n {DNS_PKG}/.MainActivity')
        deadline = time.time() + max(0, self.args.vpn_wait)
        announced = False
        while time.time() < deadline:
            time.sleep(5.0)
            try:
                if vpn_running(dev):
                    break
            except Exception:
                try:
                    dev.close()
                    dev = self.dev.connect(attempts=1)
                except Exception:
                    pass
        if not vpn_running(dev):
            raise PhaseError(
                'DNS Shield VPN is not running. On the TV remote, select OK/Allow on the '
                '"Connection request" dialog for DNS Shield, then re-run: reproduce.py --ip ... --only dns')
        print('  DNS Shield VPN running; always-on VPN set (secure namespace)')

    def phase_verify(self, dry=False):
        dev = self.dev.connect()
        results = []

        def check(name, ok, detail='', required=True):
            status = 'PASS' if ok else ('FAIL' if required else 'INFO')
            results.append((status, name, detail))
            print(f'  [{status}] {name}: {detail}')

        state_pkgs = self._state_lines()
        dis = disabled_set(dev)
        inst = installed_set(dev)
        ena = enabled_set(dev)
        check('state file', bool(state_pkgs), f'{len(state_pkgs)} entries in {self.state}')
        not_disabled = [p for p in state_pkgs if p in inst and p not in dis]
        check('all state-file packages disabled', not bool(not_disabled),
              f'disabled on device={len(dis)}, missing from disabled set={not_disabled or "none"}')
        extras = sorted(dis - set(state_pkgs))
        check('no unrecorded disabled packages', not extras, f'extras={extras or "none"}', required=False)
        check('YouTube enabled', YOUTUBE in ena and YOUTUBE not in dis, f'disabled={YOUTUBE in dis}')
        brief, is_default = resolve_home(dev)
        home_required = not self.args.skip_root
        check('HOME resolves to altvOS', brief == HOME_ACTIVITY and is_default,
              f'{brief} isDefault={is_default}', required=home_required)
        comps = dev.try_shell('dumpsys package com.amazon.tv.launcher | grep -A40 "disabledComponents" | head -45')
        for comp in ('HomeActivity_vNext', 'PreBootReceiver'):
            check(f'launcher component disabled: {comp}', comp in comps, '', required=home_required)
        check('com.amazon.tv.launcher package enabled', 'com.amazon.tv.launcher' in ena, '')
        name, code = pkg_version(dev, 'com.altvos')
        check('altvOS 0.5.0 installed', name == '0.5.0', f'versionName={name} versionCode={code}')
        dns_name, _ = pkg_version(dev, DNS_PKG)
        check('DNS Shield installed', DNS_PKG in inst, f'versionName={dns_name}')
        app = secure_get(dev, 'always_on_vpn_app')
        lockdown = secure_get(dev, 'always_on_vpn_lockdown')
        check('secure always_on_vpn_app', app == DNS_PKG, f'{app!r}')
        check('secure always_on_vpn_lockdown == 0', lockdown == '0', f'{lockdown!r}')
        vpn_up = vpn_running(dev)
        check('VPN transport up', vpn_up, 'dumpsys connectivity', required=not self.args.skip_dns)
        ping = dev.try_shell('ping -c 1 -W 2 doubleclick.net 2>&1 | head -2')
        blocked = '127.0.0.1' in ping or 'localhost' in ping
        check('doubleclick.net resolved to 127.0.0.1', blocked, ping.replace('\n', ' | ')[:120], required=not self.args.skip_dns)
        google = dev.try_shell('ping -c 1 -W 2 google.com 2>&1 | head -1')
        check('google.com resolves normally', 'PING google.com' in google and '127.0.0.1' not in google,
              google[:120], required=False)
        check('root present now (expected absent after reboot)', su_uid0(dev), 'in-memory only', required=False)

        failed = [r for r in results if r[0] == 'FAIL']
        self.logdir.mkdir(parents=True, exist_ok=True)
        report = self.logdir / 'verify.txt'
        with open(report, 'w', encoding='utf-8') as f:
            f.write(f'verify at {time.strftime("%Y-%m-%d %H:%M:%S")} (altvOS-launcher / DNS Shield / debloat)\n')
            for status, name, detail in results:
                f.write(f'[{status}] {name}: {detail}\n')
        print(f'  report: {report}')
        if failed:
            raise PhaseError(f'verification failed: {len(failed)} check(s): ' + ', '.join(r[1] for r in failed))
        print('  verify: OK')

    # -- helpers -----------------------------------------------------------
    def _state_lines(self):
        if not self.state.exists():
            return []
        return [l.strip() for l in self.state.read_text().splitlines() if l.strip() and not l.startswith('#')]

    def _assert_recorded(self, pkgs):
        recorded = set(self._state_lines())
        missing = [p for p in pkgs if p not in recorded]
        if missing:
            raise PhaseError('disabled but not recorded in state file (restore.sh would miss them): ' + ', '.join(missing))


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def parse_args(argv):
    ap = argparse.ArgumentParser(
        prog='reproduce.py', formatter_class=argparse.RawDescriptionHelpFormatter,
        description='One-command reproduction: preflight -> snapshot -> debloat1 -> debloat2 -> altvos -> root -> dns -> verify',
        epilog='Phases: ' + ', '.join(PHASES) + '\nExample: reproduce.py --ip 192.168.1.50 --only preflight,verify')
    ap.add_argument('--ip', default=os.environ.get('FIRE_TV_IP', '192.168.1.50'), help='Fire TV adb IP (default $FIRE_TV_IP or 192.168.1.50)')
    ap.add_argument('--port', type=int, default=int(os.environ.get('FIRE_TV_PORT', '5555')))
    ap.add_argument('--only', default='', help='comma-separated subset of phases to run (default: all, in order)')
    ap.add_argument('--dry-run', action='store_true', help='show what each phase would do; change nothing on the device')
    ap.add_argument('--skip-root', action='store_true', help='skip the GhostLock root phase (verify then treats HOME checks as informational)')
    ap.add_argument('--skip-dns', action='store_true', help='verify only: treat DNS/VPN checks as informational (no DNS Shield installed)')
    ap.add_argument('--approve-batch2', action='store_true', help='explicitly approve batch 2 (streaming except YouTube, voice assistant, update services)')
    ap.add_argument('--force', action='store_true', help='reinstall altvOS / DNS Shield even if the expected version is present')
    ap.add_argument('--tries', type=int, default=3, help='GhostLock root.sh attempts (default 3)')
    ap.add_argument('--vpn-wait', type=int, default=120, help='seconds to wait for the DNS Shield consent tap on the TV (default 120)')
    ap.add_argument('--altvos-apk', default='', help=f'altvOS APK path (default {DEFAULT_ALT_VOS_APK})')
    ap.add_argument('--dns-apk', default='', help=f'DNS Shield APK path (default {DEFAULT_DNS_APK})')
    ap.add_argument('--state', default='', help='disabled-package state file (default backup/disabled_by_me.txt)')
    ap.add_argument('--backup-dir', default='', help='device snapshot directory (default backup/)')
    a = ap.parse_args(argv)

    wanted = [p.strip() for p in a.only.split(',') if p.strip()] if a.only else list(PHASES)
    bad = [p for p in wanted if p not in PHASES]
    if bad:
        ap.error(f'unknown phase(s): {", ".join(bad)} (choose from {", ".join(PHASES)})')
    # keep canonical order regardless of the order typed
    a.phases = [p for p in PHASES if p in wanted]
    if a.skip_root:
        a.phases = [p for p in a.phases if p != 'root']
    return a


def main(argv=None):
    args = parse_args(argv)
    reexec_in_venv()
    require_adb_shell()
    if not KEY.exists():
        print(f'exit 4: adb key missing at {KEY}; run `adb keygen {KEY}` once or plug the device into adb once', file=sys.stderr)
        return 4

    runner = Runner(args)
    print(f'reproduce: device={args.ip}:{args.port} phases={",".join(args.phases)} dry_run={args.dry_run}')

    failures = []
    for phase in args.phases:
        label = f'{phase}' + (' (dry-run)' if args.dry_run and phase in MUTATING else '')
        print(f'\n== {label}')
        try:
            if phase == 'preflight':
                runner.phase_preflight(dry=args.dry_run)
            elif phase == 'snapshot':
                runner.phase_snapshot(dry=args.dry_run)
            elif phase == 'debloat1':
                runner.phase_debloat1(dry=args.dry_run)
            elif phase == 'debloat2':
                runner.phase_debloat2(dry=args.dry_run)
            elif phase == 'altvos':
                runner.phase_altvos(dry=args.dry_run)
            elif phase == 'root':
                runner.phase_root(dry=args.dry_run)
            elif phase == 'dns':
                runner.phase_dns(dry=args.dry_run)
            elif phase == 'verify':
                runner.phase_verify(dry=args.dry_run)
        except ApprovalRequired as exc:
            print(f'  APPROVAL REQUIRED: {exc}', file=sys.stderr)
            return 7
        except PhaseError as exc:
            msg = str(exc)
            print(f'  FAILED: {msg}', file=sys.stderr)
            failures.append((phase, msg))
            if 'adb connect' in msg or 'shell failed' in msg:
                return 4
            break
        finally:
            if phase == 'preflight' and args.phases[:1] == ['preflight'] and len(args.phases) == 1:
                runner.dev.close()

    runner.dev.close()
    if failures:
        phase = failures[0][0]
        return 6 if phase == 'verify' else 5
    print('\nreproduce: done, all requested phases OK')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
