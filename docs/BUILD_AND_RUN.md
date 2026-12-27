# Build and run

How to go from a clean checkout to the final state on a Fire TV Stick 4K 1st Gen (`mantis` / AFTMM, Fire OS 6.7.1.1 `NS6711` / `5908`). Steps are ordered so nothing depends on a later step; `reproduce.py` runs the device-side phases in the same order.

## 1. Host requirements

Tested on macOS (Apple Silicon) with Python 3.14. Linux should work with equivalent paths.

| Tool | Version / path used | Needed for |
|---|---|---|
| Python | 3.14 + venv | every job and `reproduce.py` |
| `adb_shell` | `0.4.4` (`requirements.txt`) | all Python device I/O |
| Android SDK cmdline tools | `/opt/homebrew/share/android-commandlinetools` (`ANDROID_HOME`) | altvOS, DNS Shield, GhostLock |
| Android NDK | `27.3.13750724` (`r27d`) | altvOS Rust/JNI, GhostLock exploit |
| build-tools | `34.0.0`, `35.0.0` | altvOS (`ANDROID_BUILD_TOOLS_VERSION` unset → 35.0.0), DNS Shield (`35.0.0`) |
| platforms | `android-25`, `android-34`, `android-35` | DNS Shield compiles against `android-25/android.jar` |
| JDK | 17, `/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home` | gradle, `javac`, `d8` |
| Gradle | 8.11.1, unpacked at `tools/gradle-8.11.1` (gitignored; zip at `tools/gradle-8.11.1-bin.zip`) | altvOS |
| Rust | `cargo` + `cargo-ndk` on `PATH` (`~/.cargo/bin`), target `armv7-linux-androideabi` | altvOS JNI lib |
| Slint | 1.16.1 (vendored/cargo-resolved in `refs/altVOS`) | altvOS UI |
| Ninja | `tools/ninja` (gitignored) | Slint/Skia native build |
| `git`, `make`, `sh` | system | refs, GhostLock, wrappers |

Python env:

```bash
cd <repo>
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

ADB key: all Python jobs sign with `~/.android/adbkey`. If it does not exist, create it with `adb keygen ~/.android/adbkey` (or let any adb client generate it) and accept the "Allow USB debugging" dialog on the TV. The TV must have ADB debugging enabled and the host on the same LAN.

## 2. Device address and environment variables

Nothing in the pipeline is tied to one machine or one LAN. Defaults live in the scripts; override with environment variables or `reproduce.py` flags.

| Variable | Default | Used by |
|---|---|---|
| `FIRE_TV_IP` | `192.168.1.50` | all Python jobs, `tools/shot.py`, `reproduce.py` |
| `FIRE_TV_PORT` | `5555` | same |
| `FIRE_TV_ROOT` | repo root (script location) | all jobs, `tools/build_altvos.sh`, `apps/dnsshield/build.sh` |
| `FIRE_TV_STATE` | `<root>/backup/disabled_by_me.txt` | debloat jobs, `restore.sh`/`restore.py`, `reproduce.py` |
| `FIRE_TV_BACKUP` | `<root>/backup` | `backup.py`, snapshot |
| `SHIM_ADB_IP`, `SHIM_ADB_PORT` | `192.168.1.50`, `5555` | `tools/adb_shim.py` (used by `root.sh` via `tools/adb`) |
| `ADB_SHIM` | `<root>/tools/adb` | `jobs/root_run.py` |
| `GHOSTLOCK_BIN` | `<root>/refs/ghostlock44/build/ghostlock_root` | `jobs/root_run.py`, `jobs/gl_check.py` |
| `GHOSTLOCK_ROOT_SH` | `<root>/refs/ghostlock44/root.sh` | `jobs/root_run.py` |
| `GHOSTLOCK_TAR` | `<root>/refs/ghostlock44/post_root.tar` (falls back to packing `root/post_root.sh`) | `jobs/root_run.py` |
| `ROOT_TRIES` | `3` | `jobs/root_run.py` |
| `SETTLE` | `25` | `root.sh` via `jobs/root_run.py` |
| `ANDROID_SERIAL` | `$FIRE_TV_IP:$FIRE_TV_PORT` | `jobs/root_run.py` |
| `JAVA_HOME`, `ANDROID_HOME`, `ANDROID_SDK_ROOT`, `ANDROID_BUILD_TOOLS_VERSION` | see table above; `tools/build_altvos.sh` and `apps/dnsshield/build.sh` set `JAVA_HOME`/`ANDROID_HOME` defaults | altvOS, DNS Shield |

`jobs/*.py` one-off probe scripts (`home_probe*.py`, `arm_filter_ui*.py`, `b2_probe*.py`, `install_gathin*.py`, etc.) are kept as archival evidence of the discovery work. They are not all portable and reference placeholder paths (`/path/to/firetv/...`) or fixed example addresses instead of the environment overrides. Only the pipeline jobs listed in `docs/AGENT_RUNBOOK.md` and wired into `reproduce.py` are supported.

## 3. Fetch the third-party references (gitignored)

```bash
mkdir -p refs

# altvOS at the upstream base commit, with the three local patch commits applied
git clone https://github.com/glukhsergey/altvOS.git refs/altVOS
git -C refs/altVOS checkout bd0e766
git -C refs/altVOS am "$PWD"/patches/altvos/*.patch
git -C refs/altVOS log --oneline -4     # expect 5196de2, 30baf67, 3f35ef3, bd0e766

# GhostLock 4.4 at the pinned upstream commit (adds mantis support)
git clone https://github.com/R0rt1z2/GhostLock.git refs/ghostlock44
git -C refs/ghostlock44 checkout c54a068
```

`tools/gradle-8.11.1` and `tools/ninja` are gitignored. Restore them from `tools/gradle-8.11.1-bin.zip` and `tools/ninja-mac.zip` (or use your own gradle 8.11.1 / ninja on `PATH`). `refs/ghostlock44/post_root.tar` is not tracked; either keep the original tar next to the checkout or let `jobs/root_run.py` pack the tracked `root/post_root.sh` on first use.

`refs/altVOS` is a full Flutter-free Rust + Slint + Android Gradle tree (~3 GB with `target/`). `refs/` and `fire-tv-cleanup/` are ignored by git.

## 4. Build the artifacts

### 4.1 altvOS 0.5.0

```bash
tools/build_altvos.sh
tail -3 logs/altvos_build.log      # or stdout: "BUILD SUCCESSFUL", "BUILD_RC=0"
md5 refs/altVOS/app/build/outputs/apk/debug/altvOS-armeabi-v7a-0.5.0-debug.apk
# expect 12da9b22c2150fbf81e7c50a17c8f613, 28,666,152 bytes
```

Notes:

- `tools/build_altvos.sh` sets `JAVA_HOME` (JDK 17), `ANDROID_HOME`/`ANDROID_SDK_ROOT`, puts `$HOME/.cargo/bin`, `tools/gradle-8.11.1/bin`, `tools/ninja`, `$JAVA_HOME/bin` on `PATH`, `cd`s into `refs/altVOS`, runs `gradle --no-daemon --console=plain assembleDebug`, then prints `BUILD_RC=$?`.
- The script always exits 0 because of the trailing `echo`. Check `BUILD_RC=0` in the output or `logs/altvos_build.log`. `BUILD_RC=missing-refs-altVOS` means the `refs/altVOS` checkout is missing.
- Local patches must stay applied: `3f35ef3` (API 25 / Fire OS 6 compat, Shelf IO, glass tuning), `30baf67` (persistent dock glass on scroll, soft-wall frosted backdrop, Settings entry) and `5196de2` (Apps → Home Screen in-launcher editor replacing the dead `ACTION_HOME_SETTINGS` stub). Never drop minSdk 25.
- Do not commit `refs/altVOS`; only `patches/altvos/*.patch` is tracked.

### 4.2 DNS Shield

```bash
apps/dnsshield/build.sh
md5 apps/dnsshield/build/dns-shield.apk    # expect d736c9b010c5c5efcadf25f7f578a0b0, 45,647 bytes
```

`apps/dnsshield/build.sh` is a straight `javac` → `d8` → `aapt2`/`zipalign`/`apksigner` pipeline against `platforms/android-25/android.jar`, build-tools `35.0.0`, JDK 17, output `apps/dnsshield/build/dns-shield.apk`. Gotchas: `StructPollfd.events` is `short`; pass `-classpath "$AJAR"` with JDK 17; export `JAVA_HOME` so `d8` runs.

### 4.3 GhostLock exploit

```bash
make -C refs/ghostlock44
md5 refs/ghostlock44/build/ghostlock_root     # expect f0b898b1a3d3f059adf3507c9de6f734, 296,316 bytes
```

The Makefile picks the NDK from `ANDROID_NDK_HOME`/`ANDROID_NDK_ROOT`/`$HOME/.cache/android-ndk/android-ndk-r27d`, or set `NDK=/opt/homebrew/share/android-commandlinetools/ndk/27.3.13750724`. Target is armv7 API 25 (`ghostlock_root` for `mantis-NS6711.5908`). `refs/ghostlock44/VERSION` reads `1.3.0`.

## 5. Run

```bash
# 1. read-only plan
./.venv/bin/python reproduce.py --ip "$FIRE_TV_IP" --dry-run

# 2. full run; batch 2 is gated on the flag
./.venv/bin/python reproduce.py --ip "$FIRE_TV_IP" --approve-batch2 --vpn-wait 120

# 3. after the on-TV DNS Shield consent tap (or if the dns phase timed out waiting)
./.venv/bin/python reproduce.py --ip "$FIRE_TV_IP" --only dns --force
./.venv/bin/python reproduce.py --ip "$FIRE_TV_IP" --only verify

# 4. optional: reboot the TV via adb, wait ~25 s, verify persistence
./tools/adb reboot
sleep 25
./.venv/bin/python reproduce.py --ip "$FIRE_TV_IP" --only verify
```

`reproduce.py` details:

- Re-execs itself into `.venv/bin/python` when that exists; run it with `python3` or the venv interpreter, either works.
- Prints the plan, runs each phase's job with `FIRE_TV_*` / `SHIM_ADB_*` / `ANDROID_SERIAL` set, tees job output to `logs/reproduce/<phase>.out`, and writes the verify matrix to `logs/reproduce/verify.txt` (both gitignored).
- Exit codes: `0` ok · `2` usage · `3` missing `adb_shell` · `4` device unreachable / preflight failed · `5` a phase failed · `6` verify failed · `7` batch-2 approval required.
- `--dry-run` is read-only: no snapshots, no pushes, no settings writes, no `am start`.
- `debloat1`/`debloat2` skip if their package sets are already disabled. `debloat2` still enforces YouTube-enabled if skipped.
- `altvos` skips when `versionName=0.5.0` unless `--force`. `root` skips when `su -c id` already returns `uid=0` (root is in-memory and gone after a reboot). `dns` skips the install when `com.altvos.dnsshield` is present unless `--force`, but always resets the secure always-on VPN settings.
- `root` succeeds only when `su -c id` returns `uid=0` within 90 s after `root_run.py`; `root.sh`'s rc is logged as informational.
- No phase reboots, flashes, downgrades, or uninstalls anything.

Single phases and manual equivalents are in `docs/AGENT_RUNBOOK.md`.

## 6. Restore / roll back

```bash
./restore.sh --dry-run                  # lists every package in backup/disabled_by_me.txt + current state
./restore.sh                            # pm enable --user 0 for each
./restore.sh --dry-run --all-baseline   # also lists packages disabled by the device baseline
```

Restoring packages does not undo the component-level disable of `HomeActivity_vNext` / `PreBootReceiver` or the HOME preference; those are root-only edits and are described in `docs/HANDOFF.md`. `restore.sh` uses `.venv/bin/python` if present, otherwise `python3`, and reads `FIRE_TV_IP`, `FIRE_TV_PORT`, `FIRE_TV_STATE`.

## 7. Expected outputs / sanity checks

| Check | Command | Expected |
|---|---|---|
| Disabled count | `./tools/adb shell 'pm list packages -d \| wc -l'` | `44` |
| State file | `wc -l backup/disabled_by_me.txt` | 44 lines, md5 `9fa414a214de536b41b993b33e9d73f4` |
| Restore dry-run | `./restore.sh --dry-run` | `Targets: 44 package(s)`, all `(currently: disabled)` |
| HOME | `cmd package resolve-activity --brief -c android.intent.category.HOME -a android.intent.action.MAIN` | `com.altvos/.LauncherActivity`, `isDefault=true` |
| Launcher components | `dumpsys package com.amazon.tv.launcher \| grep -A3 disabledComponents` | `HomeActivity_vNext`, `PreBootReceiver` |
| YouTube | `dumpsys package com.amazon.firetv.youtube \| grep -m1 "User 0:"` | `enabled=1` |
| Always-on VPN | `settings get secure always_on_vpn_app; settings get secure always_on_vpn_lockdown` | `com.altvos.dnsshield` / `0` |
| Block probe | `ping -c 1 -W 2 doubleclick.net` | `127.0.0.1` |
| Control probe | `ping -c 1 -W 2 google.com` | real address |
| altvOS installed | `dumpsys package com.altvos \| grep -E "versionCode\|versionName"` | `versionCode=7 minSdk=25 targetSdk=35`, `versionName=0.5.0` |
| Root (only before reboot) | `./tools/adb_shim.py shell '/system/xbin/su -c id'` | `uid=0` (and `getenforce` → `Permissive`) |

If any of these differ, re-run `reproduce.py --only verify` and read the failing check; the phase logs under `logs/reproduce/` show the job output that produced it.
