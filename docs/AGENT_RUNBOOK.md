# Agent runbook

Step-by-step command reference for an operator or an agent reproducing this project against a Fire TV Stick 4K 1st Gen (`mantis` / AFTMM, Fire OS 6.7.1.1 `NS6711` / `5908`). Everything here was executed by hand once; `reproduce.py` wraps the same jobs in the same order.

Read the Forbidden section before touching the device. It is not advisory.

## 0. Ground rules (hard constraints)

| Rule | Meaning in practice |
|---|---|
| Disable only, never uninstall | Only `pm disable-user --user 0 <pkg>`. No `pm uninstall`, no `pm uninstall --user 0`, no `adb uninstall`. |
| Every disable is recorded | `backup/disabled_by_me.txt` must contain every disabled package before the next one is touched. `restore.sh` reads only this file. |
| No further batch | Batch 1 (28) and batch 2 (13 kept + 3 root-only) are the complete approved set. Do not disable anything else without the operator's explicit approval. |
| YouTube stays enabled | `com.amazon.firetv.youtube` is excluded from batch 2. If a batch-2 run disables it, run `jobs/reenable_youtube.py`. |
| Casting untouched | Do not disable or alter any cast/receiver package (`com.amazon...mediabrowserservice`, DIAL, etc.). |
| Launcher package stays enabled | `com.amazon.tv.launcher` remains installed and enabled; only the components `HomeActivity_vNext` and `PreBootReceiver` are disabled. `com.amazon.tv.settings.v2` untouched. |
| No firmware writes | Never flash or write preloader / LK / TEE / boot / recovery; never `fastboot`, never downgrade the firmware. GhostLock 4.4 is in-memory root only. |
| No AdGuard TV / no third-party ad-block app | DNS filtering is the self-built `com.altvos.dnsshield` only. |
| Always-on VPN lives in `secure` settings | `settings get secure always_on_vpn_app` and `always_on_vpn_lockdown`. The `global` namespace returns `null`. |
| No pushes or accounts | Do not `git push`, do not create GitHub accounts/repos, do not sign into third-party services without the operator asking. |
| Batch 2 needs approval | `reproduce.py` refuses batch 2 without `--approve-batch2` and exits 7. |
| altvOS floor is minSdk 25 | Never drop minSdk 25; upstream main is minSdk 26 and will not install on Fire OS 6. Keep the local patch commits (`3f35ef3`, `30baf67`, `5196de2`). |

## 1. One-command path

```bash
cd <repo>
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

# read-only plan of every phase — changes nothing on the device
./.venv/bin/python reproduce.py --ip <fire-tv-ip> --dry-run

# full run (root + DNS Shield consent required)
./.venv/bin/python reproduce.py --ip <fire-tv-ip> --approve-batch2

# verify only, any time
./.venv/bin/python reproduce.py --ip <fire-tv-ip> --only verify
```

`reproduce.py` re-execs into `.venv/bin/python` if it exists. Flags:

| Flag | Effect |
|---|---|
| `--ip`, `--port` | Target address (default `$FIRE_TV_IP` or `192.168.1.50`, port `5555`). |
| `--only a,b,c` | Run a subset of `preflight, snapshot, debloat1, debloat2, altvos, root, dns, verify`. |
| `--dry-run` | Print what each selected phase would run; make no change. |
| `--approve-batch2` | Required for the `debloat2` phase. |
| `--skip-root` | Skip the `root` phase; `verify` then treats HOME/component checks as informational. |
| `--skip-dns` | `verify` treats VPN/DNS checks as informational. |
| `--tries N` | Attempts passed to `root.sh` (default 3). |
| `--vpn-wait S` | Seconds to wait for the on-TV DNS Shield consent tap (default 90). |
| `--force` | Reinstall altvOS / DNS Shield even if already present. |
| `--altvos-apk`, `--dns-apk` | Alternate APK paths (default `refs/altVOS/.../altvOS-armeabi-v7a-0.5.0-debug.apk`, `apps/dnsshield/build/dns-shield.apk`). |
| `--state`, `--backup-dir` | State file and snapshot directory (default `backup/disabled_by_me.txt`, `backup/`). |

Exit codes: `0` ok · `2` usage · `3` dependencies missing · `4` device unreachable / preflight failed · `5` phase failed · `6` verification failed · `7` batch-2 approval required.

Phase order and what each one calls:

| Phase | Job / action | Mutates | Gate / success criterion |
|---|---|---|---|
| `preflight` | in-process `adb_shell` probes | no | `sys.boot_completed=1`; prints device identity, disabled count, HOME, VPN state. Warns if not `mantis`/`sheldon`/`sheldonp` or if `mantis` display id ≠ `NS6711`. |
| `snapshot` | `backup.py <ip> <backup-dir>` | local `backup/` | Snapshot saved; creates empty state file if missing, never overwrites an existing one. |
| `debloat1` | `jobs/debloat_batch1.py` | device + state file | All 28 batch-1 packages in `pm list packages -d` and recorded in the state file. |
| `debloat2` | `jobs/debloat_batch2.py`, then `jobs/reenable_youtube.py` if needed | device + state file | Requires `--approve-batch2`. All batch-2 targets disabled except the known-refused/absent set (`ota`, `ota.override`, `rdmapplication`, `alexashopping`), YouTube enabled, all newly disabled packages recorded. |
| `altvos` | `jobs/altvos_install_050.py <apk>` | device | Skipped if `versionName=0.5.0` unless `--force`. Checks `versionName=0.5.0` after install. |
| `root` | `jobs/gl_check.py` then `jobs/root_run.py` | device (in-memory root) | `gl_check` rc=0; success = `su -c id` returns `uid=0` within 90 s of `root_run.py` finishing, not `root.sh`'s rc. |
| `dns` | `jobs/dns_install.py` if not installed; `settings put secure always_on_vpn_app/lockdown`; `am start` + wait | device | VPN transport appears in `dumpsys connectivity`. First time: tap OK/Allow on the TV for DNS Shield's connection request, or re-run `--only dns --vpn-wait 180`. |
| `verify` | in-process checks | local `logs/reproduce/verify.txt` | Fails unless: all state-file packages disabled, YouTube enabled, HOME resolves to `com.altvos/.LauncherActivity` with `isDefault=true`, launcher components disabled, `com.amazon.tv.launcher` enabled, altvOS 0.5.0, DNS Shield installed, secure VPN app + lockdown=0, VPN transport up, `doubleclick.net` → `127.0.0.1` (root and DNS checks informational only with `--skip-root` / `--skip-dns`). |

`reproduce.py` never reboots the device. Reboot survival is checked separately (step 4 below).

## 2. Manual per-phase commands

Use these if a phase fails or you want to run pieces by hand. All jobs accept `FIRE_TV_IP`, `FIRE_TV_PORT`, `FIRE_TV_ROOT`, `FIRE_TV_STATE`, `FIRE_TV_BACKUP`; `tools/adb` and `tools/adb_shim.py` read `SHIM_ADB_IP` / `SHIM_ADB_PORT`.

```bash
export FIRE_TV_IP=<fire-tv-ip>
export FIRE_TV_PORT=5555
```

Connectivity / identity (read-only):

```bash
./tools/adb shell 'getprop ro.product.device; getprop ro.build.display.id; getprop ro.build.version.incremental; getprop ro.build.version.sdk'
./tools/adb shell 'pm list packages -d | wc -l'        # expect 44 in the final state
./tools/adb shell 'getprop sys.boot_completed'         # expect 1
```

`adb_shell` (used by every Python job) authenticates with `~/.android/adbkey`. Generate it once with `adb keygen ~/.android/adbkey` or let any `adb` client create it; accept the "Allow USB debugging" prompt on the TV with the remote.

Snapshot (read-only device, writes local `backup/`):

```bash
./.venv/bin/python backup.py "$FIRE_TV_IP" backup
```

Batch 1: 28 packages (metrics/logs/ads/telemetry)

```bash
./.venv/bin/python jobs/debloat_batch1.py
```

Batch 2: only after approval

```bash
./.venv/bin/python jobs/debloat_batch2.py
./.venv/bin/python jobs/reenable_youtube.py     # guard: makes sure YouTube is enabled again
```

Expected in batch 2 output: `refused: 3` (`SecurityException: Cannot disable a protected package` for `com.amazon.device.software.ota`, `.override`, `com.amazon.device.rdmapplication`) and `absent: 1` (`com.amazon.alexashopping` not installed on 6.7.1.1), with `disabled: 14` and `disabled now (42)`. YouTube rollback brings the count to 41. The three refused packages are disabled later by `root/post_root.sh` as uid 0.

altvOS 0.5.0 (built per `docs/BUILD_AND_RUN.md`)

```bash
./.venv/bin/python jobs/altvos_install_050.py
# or a custom APK path:
./.venv/bin/python jobs/altvos_install_050.py "$PWD/refs/altVOS/app/build/outputs/apk/debug/altvOS-armeabi-v7a-0.5.0-debug.apk"
```

Root gate + root:

```bash
./.venv/bin/python jobs/gl_check.py
ROOT_TRIES=3 ./.venv/bin/python jobs/root_run.py
# verify root independently — this is the success criterion:
./tools/adb_shim.py shell '/system/xbin/su -c id'
```

`jobs/root_run.py` runs `sh refs/ghostlock44/root.sh <post_root.tar> <tries>` with `tools/adb` as `ADB`. Environment overrides: `GHOSTLOCK_BIN`, `GHOSTLOCK_ROOT_SH`, `GHOSTLOCK_TAR`, `ADB_SHIM`, `SETTLE`, `ROOT_TRIES`. If `GHOSTLOCK_TAR` is not set and `refs/ghostlock44/post_root.tar` is absent, it packs the tracked `root/post_root.sh` into `logs/root_run/post_root.tar` and uses that.

`root.sh` returning rc=1 and printing `Failed after N attempts` is not proof root failed: in the tested run attempt 2 reached `[ROOT] uid=0 daemon` and mounted `/system/xbin/su` before the transport dropped, and `root.sh` counted it as failed. Poll `su -c id` (like `reproduce.py` does) and retry with `--only root --tries 5` if needed.

DNS Shield:

```bash
apps/dnsshield/build.sh                                   # build the APK
./.venv/bin/python jobs/dns_install.py                    # push + install + launch (asks for on-TV consent)
./tools/adb shell 'settings put secure always_on_vpn_app com.altvos.dnsshield'
./tools/adb shell 'settings put secure always_on_vpn_lockdown 0'
./tools/adb shell 'dumpsys connectivity | grep -E "Transports: VPN" | head -2'
./tools/adb shell 'ping -c 1 -W 2 doubleclick.net 2>&1 | head -2'    # expect 127.0.0.1
./tools/adb shell 'ping -c 1 -W 2 google.com 2>&1 | head -1'         # expect real address
```

If the VPN is not up, launch `com.altvos.dnsshield/.MainActivity` on the TV and select OK/Allow on the connection request, then re-run `reproduce.py --only dns`.

Restore dry-run / restore:

```bash
./restore.sh --dry-run     # must print Targets: 44 package(s) and no "not disabled"
./restore.sh               # re-enables every listed package (mutating)
```

## 3. Post-reboot verification

`reproduce.py` does not reboot. After the operator reboots the TV, wait 20–30 s, then:

```bash
./.venv/bin/python reproduce.py --ip "$FIRE_TV_IP" --only verify
```

Or by hand:

```bash
./tools/adb shell 'pm list packages -d | wc -l'                                  # 44
./tools/adb shell 'cmd package resolve-activity --brief -c android.intent.category.HOME -a android.intent.action.MAIN | tail -2'   # com.altvos/.LauncherActivity, isDefault=true
./tools/adb shell 'dumpsys package com.amazon.tv.launcher | grep -A3 disabledComponents'   # HomeActivity_vNext, PreBootReceiver
./tools/adb shell 'settings get secure always_on_vpn_app; settings get secure always_on_vpn_lockdown'  # com.altvos.dnsshield / 0
./tools/adb shell 'ping -c 1 -W 2 doubleclick.net 2>&1 | head -2'                # 127.0.0.1
./tools/adb shell 'which su; /system/xbin/su -c id 2>&1 | head -1'               # su gone after reboot (expected)
```

`reproduce.py --only snapshot` writes the raw snapshot to `backup/`, which is gitignored (contains serial/SSID/settings). Do not commit anything from `backup/` except `disabled_by_me.txt`.

## 4. Gotchas observed on this firmware

- `cmd wifi` → `No shell command implementation.`; `svc wifi` prints `Killed`. Do not use Wi-Fi toggling as a probe.
- `ps -A` unsupported; use `ps | grep`.
- `/system/bin/resolve-activity` absent; use `cmd package resolve-activity` (and `am start`, which works).
- `adb_shell` raw `reboot` hangs; use `./tools/adb reboot`.
- Device has `md5sum` but no `sha256sum`.
- Intermittent `ConnectionResetError` / `TcpTimeoutException` on screencap and long pushes; jobs retry; wait ~20–30 s after boot and ~8 s after a launcher restart before screenshots.
- `dumpsys connectivity` includes the LAN/ISP `Domains:` line; never paste raw connectivity output into tracked files.
- `com.amazon.firehomestarter` was disabled by `root/post_root.sh` (needs root); it is the third package in `ROOT_PACKAGES` and part of the final 44.
- Settings entry: `com.amazon.tv.launcher/.ui.MainSettingsActivity`; BACK returns to altvOS. `Settings.ACTION_SETTINGS` trampolines to HOME instead.

## 5. Where the evidence lives

- `docs/DEVICES.md`: tested device matrix, exact firmware identity, artifact hashes.
- `docs/HANDOFF.md`: final live state, UI/DNS details, closed routes.
- `docs/ROOT_ASSESSMENT.md`: root options, profile, forbidden list.
- `docs/logs/`: scrubbed curated run logs with `docs/logs/README.md` explaining stale snapshots and how to read `root.sh` rc=1.
- `docs/BUILD_AND_RUN.md`: toolchain, how to build altvOS, DNS Shield, GhostLock, and run `reproduce.py` from scratch.
