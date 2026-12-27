# FireKernel: Fire TV Stick 4K (`mantis`) debloat, custom launcher, DNS filter, root notes

This repo documents everything done to one Fire TV Stick 4K (1st Gen, AFTMM / `mantis`, Fire OS 6.7.1.1 / `NS6711`, Android 7.1.2 / API 25):

1. Reversible debloat (44 packages disabled, nothing uninstalled).
2. altvOS 0.5.0 patched for Fire OS 6, made the persistent default HOME, with persistent glass/acrylic UI on scroll.
3. DNS Shield, a tiny self-built `VpnService` DNS ad-blocker (no third-party app), set as always-on VPN.
4. GhostLock 4.4 `mantis-NS6711.5908` temporary in-memory root, used only to persist package/component/HOME state. No firmware, bootloader, LK, TEE or recovery partition was ever written.
5. The discovery work behind all of it (framework decompilation notes, closed routes, failed attempts) in `docs/`.

Everything below was verified across a full reboot. Current live state is in `docs/HANDOFF.md`, the root assessment in `docs/ROOT_ASSESSMENT.md`, and the plain-language writeup in `README.md` (what the project is, every exploit and primitive used, and how this root is classified).

## Reproduction bundle

A third party can reproduce the whole job from this repo:

- `reproduce.py` walks `preflight → snapshot → debloat1 → debloat2 → altvos → root → dns → verify` in one command. Batch 2 needs `--approve-batch2`; `--dry-run` changes nothing. Usage and exit codes are in `docs/BUILD_AND_RUN.md`.
- `docs/BUILD_AND_RUN.md` covers the host toolchain, refs fetch, altvOS / DNS Shield / GhostLock builds, and sanity checks.
- `docs/AGENT_RUNBOOK.md` has the exact per-phase commands, what each phase may change, and the hard constraints and forbidden actions.
- `docs/DEVICES.md` lists the tested device matrix (only `mantis` / `AFTMM`; `sheldon` / `sheldonp` are untested) and artifact hashes.
- `docs/logs/` holds scrubbed curated run logs with an index and reading notes in `docs/logs/README.md`.
- `tools/adb` wraps the Python `adb_shim.py` so GhostLock's `root.sh` can call it as a single `ADB` token.

## Screenshots

| Home | After Reboot |
|---|---|
| ![Home](docs/screenshots/altvos_050_launcher.png) | ![After Reboot](docs/screenshots/ui_050_after_reboot.png) |

| Stained Glass | DNS Shield Active |
|---|---|
| ![Stained Glass](docs/screenshots/ui_050_scrolled.png) | ![DNS Shield Active](docs/screenshots/dns_shield_ui2.png) |

## Final state

| Area | Result |
|---|---|
| Debloat | 44 packages disabled (`backup/disabled_by_me.txt`), 28 batch 1 + 13 approved batch 2 + 3 from the root post-script (`com.amazon.device.software.ota`, `.override`, `com.amazon.firehomestarter`). YouTube and casting untouched. `restore.sh --dry-run` clean. |
| HOME | `com.altvos/.LauncherActivity` is the default HOME (`cmd package set-home-activity`), Amazon `HomeActivity_vNext` + `PreBootReceiver` disabled at component level, `com.amazon.tv.launcher` package still enabled (it hosts Settings). HOME key stays on altvOS, no Amazon flash. |
| altvOS | 0.5.0 (versionCode 7, minSdk 25) on upstream `bd0e766` + local patches `3f35ef3`, `30baf67` and `5196de2` (see `patches/altvos/`). Persistent glass on scroll, soft-wall frosted backdrop, duplicate caption removed, Settings entry opens `com.amazon.tv.launcher/.ui.MainSettingsActivity` and BACK returns to altvOS. Apps → Home Screen is an in-launcher editor page (lists every installed app, toggles `On Home Screen` / `Hidden`) replacing Fire OS 6's dead `ACTION_HOME_SETTINGS` compliance stub. |
| DNS Shield | `com.altvos.dnsshield` 1.0.0, local VPN tun `10.111.222.1/32`, DNS `10.111.222.2/32`, forwards UDP/53 to AdGuard DNS `94.140.14.14` / `94.140.15.15`, `BootReceiver`, always-on VPN. `doubleclick.net` → `127.0.0.1`, `google.com` resolves. |
| Root | GhostLock 4.4 `mantis-NS6711.5908`, uid 0 achieved on attempt 2 (attempt 1: watchdog reboot). In-memory only; persistent effects are package/component/HOME/VPN state in `/data`. Re-run `root.sh` if root is needed again. |

## Repository layout

```
.
├── README.md                     # main writeup: what this is, every exploit/primitive, root classification
├── FireKernel.md
├── requirements.txt              # adb_shell==0.4.4
├── reproduce.py                  # one-command orchestrator: preflight → … → verify
├── restore.sh / restore.py       # re-enable every disabled package from backup/disabled_by_me.txt
├── backup.py                     # read-only device snapshot (pm list, getprop, settings)
├── launch_job.sh, run_job.sh, run_repo_job.sh   # macOS launchd wrapper for LAN-access jobs
├── auth_wait.py, adb_auth_wait.py, netcheck.py  # one-off connection helpers
├── apps/
│   └── dnsshield/                # DNS Shield app: Java source, manifest, res, build.sh, gen_assets.py
│       └── build/dns-shield.apk  # signed debug APK (md5 d736c9b010c5c5efcadf25f7f578a0b0)
├── backup/
│   └── disabled_by_me.txt        # the 44 disabled packages (state file for restore.sh)
├── docs/
│   ├── BUILD_AND_RUN.md          # toolchain, builds, reproduce.py usage, sanity checks
│   ├── AGENT_RUNBOOK.md          # per-phase commands, constraints, forbidden actions
│   ├── DEVICES.md                # tested device matrix + artifact hashes
│   ├── ROOT_ASSESSMENT.md        # root options, GhostLock profile, phases 0–6, forbidden list
│   ├── HANDOFF.md                # device state, UI/DNS details, closed routes, framework cache notes
│   ├── logs/                     # scrubbed curated run logs (see docs/logs/README.md)
│   └── screenshots/              # curated UI captures
├── jobs/                         # pipeline jobs + archival one-off probes (not all portable)
├── patches/
│   └── altvos/                   # 0001 (API-25/Shelf/glass tuning), 0002 (persistent glass + settings)
├── root/
│   └── post_root.sh              # GhostLock --exec payload used to persist HOME/OTA state
└── tools/
    ├── adb                       # wrapper: runs adb_shim.py with the venv python (used as ADB by root.sh)
    ├── adb_shim.py               # adb CLI shim (chunked push, shell, reboot) used by GhostLock root.sh
    ├── adb_fake.py               # fake adb for host simulation of root.sh
    ├── shot.py                   # screenshot grabber
    └── build_altvos.sh           # local altvOS build script
```

Not tracked (see `.gitignore`): `refs/` (third-party clones and altVOS build tree, ~3.3 GB), `.venv/`, `tools/gradle*`, `tools/ninja*`, `fire-tv-cleanup/` (upstream checkout), and the raw device backup snapshot in `backup/` (contains serial, SSID and settings). Raw run output (`/logs/`, generated plists in `/launchd/`) is local-only and not shipped; `docs/logs/` and `docs/screenshots/` hold the curated record.

## Setup

Tested on macOS with Python 3.14 and JDK 17. The pipeline is location- and address-independent: scripts resolve the repo root from their own path (or `FIRE_TV_ROOT`) and take the device address from `--ip` / `FIRE_TV_IP` (default `192.168.1.50`) and `--port` / `FIRE_TV_PORT` (default `5555`). All variables are listed in `docs/BUILD_AND_RUN.md`.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

```bash
# Plan only, no changes on the device
./.venv/bin/python reproduce.py --ip <firetv-ip> --dry-run

# Full reproduction (batch 2 is gated on explicit approval)
./.venv/bin/python reproduce.py --ip <firetv-ip> --approve-batch2

# Verify current state
./.venv/bin/python reproduce.py --ip <firetv-ip> --only verify

# Device snapshot (read-only)
./.venv/bin/python backup.py <firetv-ip>

# Restore all packages disabled by this workspace
./restore.sh --dry-run
./restore.sh
```

`jobs/*.py` one-off probe scripts are kept as archival evidence of the discovery work and are not all portable: some reference placeholder paths (`/path/to/firetv/...`) or fixed example addresses. Only the pipeline jobs wired into `reproduce.py` and documented in `docs/AGENT_RUNBOOK.md` are supported. On macOS, jobs that talk to the TV directly via `adb_shell` may need to run through `launch_job.sh` to get Local Network access; from a normal terminal they usually run directly.

## Components

### 1. Debloat and restore

- State file: `backup/disabled_by_me.txt` (44 entries). Anything disabled later must be appended there.
- `restore.sh [--dry-run] [--all-baseline] [--ip <ip>]` re-enables every listed package with `pm enable --user 0`, then verifies.
- `jobs/debloat_batch1.py` (28 packages, metrics/logs/ads) and `jobs/debloat_batch2.py` (13 packages: streaming services except YouTube, voice assistant, update services). `jobs/reenable_youtube.py` is the guard/rollback for YouTube.
- Only packages are disabled; nothing is uninstalled, and any package can be re-enabled at any time.

### 2. altvOS 0.5.0 patches (`patches/altvos/`)

Upstream: <https://github.com/glukhsergey/altvOS> at `bd0e766`.

- `0001-local-Fire-OS-6-API-25-compat-Shelf-IO-compat-UI-gla.patch`: minSdk 25 / API 25 compatibility (`src/compat.rs`), Shelf IO fix, glass/motion tuning, removal of the centered hero popup.
- `0002-local-persistent-dock-glass-on-scroll-soft-wall-fros.patch`: `ui/launcher.slint` soft blurred wallpaper (`basic-soft-wall`) crossfade, glass wash + diagonal sheen, caption only for banner/settings/moving; `ui/dock-es2.frag` + `src/android/glass/es2.rs` (`softened` sampler on TEXTURE2, frosted blend, 120/255 wash, persistent glint, `render_pass::<3>`); `DeviceSettings.java` → `systemSettings()` opens `com.amazon.tv.launcher/.ui.MainSettingsActivity`.
- `0003-local-fix-Home-Screen-app-editor-replace-dead-HOME_SET.patch`: `DeviceSettings.java` Apps → Home Screen opens the in-app `home` page (rows `homeapp:<pkg>`, value `On Home Screen`/`Hidden`, from `host.order()` lines prefixed `!`); `src/android/settings.rs` `State::setting()` intercepts `homeapp:` and toggles via `hide_at`/`restore_at`; `src/android.rs` factors `hide_at`/`restore_at` out of `hide`/`restore`; `Language.java` adds `settings.home_shown`/`settings.home_hidden` in all five languages. Works without root because altVOS owns its own `order` preference.

```bash
git clone https://github.com/glukhsergey/altvOS.git refs/altVOS
git -C refs/altVOS checkout bd0e766
git -C refs/altVOS am "$PWD"/patches/altvos/*.patch
# build: tools/build_altvos.sh (gradle 8.11.1 + NDK r27 + JDK 17)
```

- The patch `From:` headers are neutral (`local <local@localhost>`). Applying them with `git am` on `bd0e766` reproduces the same tree as the local `5196de2` build, but the resulting commit hashes differ from the ones cited above (those belong to the operator's local `refs/altVOS` branch).

The built APK installed on the device is `altvOS-armeabi-v7a-0.5.0-debug.apk` (28,666,152 bytes, md5 `12da9b22c2150fbf81e7c50a17c8f613`, incl. `5196de2`), confirmed at `/data/app/com.altvos-2/base.apk`. The previous build (`3a5d09df2066bd6001da7b867e0277ce`, 28,665,256 bytes, patches `3f35ef3`+`30baf67`) is superseded. An earlier intermediate 0.5.0 build (14,867,696 bytes, md5 `d24529c684fe30e8eded81a0e3524191`) was replaced by the final rebuild and appears only in `docs/logs/altvos_install_050.txt`; see `docs/logs/README.md`. Never drop minSdk 25: upstream main is minSdk 26 and will not install on Fire OS 6.

### 3. DNS Shield (`apps/dnsshield/`)

The DNS filter is our own `VpnService` app; no third-party ad-block app is involved:

- `DnsVpnService.java`: tun `10.111.222.1/32`, DNS `10.111.222.2/32`, MTU 1500, 6-thread pool, `Os.poll` 500 ms, EDNS0 1232, SERVFAIL/TC builders, upstreams `94.140.14.14` then `94.140.15.15`.
- `MainActivity.java`: dark glass TV UI with `VpnService.prepare` consent flow.
- `BootReceiver.java`: restarts on `BOOT_COMPLETED` if pref `dns_shield/enabled` is true.

```bash
apps/dnsshield/build.sh          # → apps/dnsshield/build/dns-shield.apk
# install + enable: jobs/dns_install.py
adb shell settings put secure always_on_vpn_app com.altvos.dnsshield   # lockdown NOT set
adb shell settings put secure always_on_vpn_lockdown 0
```

Build gotchas: `StructPollfd.events` is `short`; `javac -classpath "$AJAR"` only on JDK 17; export `JAVA_HOME` for `d8`.

### 4. Root (`root/post_root.sh`, `docs/ROOT_ASSESSMENT.md`)

- Tool: GhostLock 4.4 (`refs/ghostlock44`, upstream commit `c54a068`, profile `mantis-NS6711.5908`), in-memory root (CVE-2026-43499 "IonStack"). Profile gate `gl_check` rc=0, host simulation rc=0.
- `root/post_root.sh` is the `ghostlock_root --exec` payload: disables OTA + `HomeActivity_vNext` + `PreBootReceiver` + `com.amazon.firehomestarter`, pins altvOS as HOME, and checks HOME key / Settings / BACK behavior.
- Root is volatile; after reboot `su` is gone and `/data/local/tmp/gl/` still holds the artifacts if root is needed again.
- Forbidden and never done: preloader / LK / TEE / boot / recovery writes, downgrades, firmware flashing.

### 5. Discovery notes

- `docs/ROOT_ASSESSMENT.md`: Fire OS 6.7.1.1 profile, app-level vs component-level disable semantics, what locks the shell out of component state (`setEnabledSetting` SHELL_UID guard), root candidates and why GhostLock was chosen.
- `docs/HANDOFF.md`: device state, altvOS UI details, closed routes table (accessibility HOME filter blocked at bind by the Amazon authorizer, preferred-home skipped by priority shortcut in `chooseBestActivity`, shell component-disable blocked), decompiled framework cache map (services.jar, fosservices, fosinit), operational gotchas.
- `jobs/`: pipeline jobs (`debloat_batch*.py`, `reenable_youtube.py`, `altvos_install_050.py`, `gl_check.py`, `root_run.py`, `dns_install.py`, `health_check.py`, …) plus archival probe scripts kept as-is (`home_probe*.py`, `arm_filter_ui*.py`, etc.) that may not be portable.
- `docs/BUILD_AND_RUN.md`, `docs/AGENT_RUNBOOK.md`, `docs/DEVICES.md`, `docs/logs/`: the reproduction bundle: how to build/run everything, per-phase commands and constraints, tested devices and hashes, scrubbed run logs.

## External references

| Repo | Pin | Used for |
|---|---|---|
| [glukhsergey/altvOS](https://github.com/glukhsergey/altvOS) | `bd0e766` + `patches/altvos` | custom launcher |
| GhostLock 4.4 (`refs/ghostlock44`, upstream pin `c54a068`) | `c54a068` | Mantis temporary root |
| [itsmeterrylin/fire-tv-cleanup](https://github.com/itsmeterrylin/fire-tv-cleanup) | local dirty working tree | debloat rules + gathin launcher experiment |
| [humblemuzzu/dumbtv](https://github.com/humblemuzzu/dumbtv) | `c14a518` | debloat list reconciliation |
| `refs/firetv-clean-root` | `c6b01c0` | root research |
| `refs/GhostLock-sheldon`, `refs/ghostlock` | `32cec53`, `8ebd909` | root research |

## Notes

- `com.amazon.tv.launcher` package stays enabled (only the components `HomeActivity_vNext` and `PreBootReceiver` are disabled); `com.amazon.tv.settings.v2` untouched; casting untouched.
- gathin (`com.gathin.tvhome`, the old first-build launcher that reappeared whenever altVOS exited) was removed on 2026-12-26: `pm uninstall com.gathin.tvhome` → `Success`. HOME candidates are now only `com.altvos/.LauncherActivity` (default) and `com.amazon.tv.settings.v2/.system.FallbackHome`; `am force-stop com.altvos` + HOME returns to altVOS. The APK is kept locally at `fire-tv-cleanup/launcher/app/build/outputs/apk/release/app-release.apk` (md5 `4cdd10c25a8c98ea55e4c9ceaa943163`) for reinstall only if ever needed.
- Hardware values in docs are from the original device; serial, SSID and raw backup snapshot were left out of the repository.
