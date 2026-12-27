# Tested devices and artifacts

## Device matrix

| Device | Codename / model | Platform | Status in this project |
|---|---|---|---|
| Fire TV Stick 4K (1st Gen) | `mantis` / `AFTMM` | Fire OS 6.7.1.1 (`NS6711` / build `5908`), incremental `0011644900484`, security patch `2025-11-01`, Android 7.1.2 / API 25, kernel `4.4.120+` armv7l, MediaTek MT8695, 1920×1080 @ 320 dpi, GLES2 | Tested end to end: debloat 44, altvOS 0.5.0 default HOME, GhostLock 4.4 root, DNS Shield always-on VPN, all verified across a reboot. |
| Fire TV Stick Lite | `sheldon` | Fire OS 6 / kernel 4.4 | Supported by the upstream GhostLock 4.4 README; not tested here. No device-specific profile, package list, HOME priority or screenshot evidence exists for it in this repo. |
| Fire TV Stick 3rd Gen | `sheldonp` | Fire OS 6 / kernel 4.4 | Same as above: upstream-supported, untested here. |

Anything not in the first row is an extrapolation. `jobs/gl_check.py` prints `profile=<built-in> target=mantis-NS6711.5908 verification=derived-untested exploit_path=configfs-mm-reclaim-v1`; do not run the root phase on another model without reading `refs/ghostlock44/README.md` and checking the goal profile.

### Tested `mantis` identity

| Field | Value |
|---|---|
| `ro.product.device` / `ro.product.model` | `mantis` / `AFTMM` |
| `ro.build.display.id` / `ro.build.version.incremental` | `NS6711` / `0011644900484` |
| `ro.build.fingerprint` | `Amazon/mantis/mantis:6.0/NS6711/5908N:user/amz-p,release-keys` |
| Android / SDK / kernel | 7.1.2 / 25 / `4.4.120+ armv7l` |
| Security patch | `2025-11-01` |
| Verified boot / dm-verity | `ro.boot.verifiedbootstate=green`, `ro.boot.veritymode=eio` |
| SoC / GPU | `mt8695` (`ro.boot.hardware=mt8695`), live GL path ES2 |
| Display | 1920×1080, density 320 |
| Baseline packages | 190 installed, 0 disabled |
| Device tools present | `base64 find gzip md5sum sh tar toybox` (no `sha256sum`) |
| Shell limits | `cmd wifi` → `No shell command implementation.`; `svc wifi` prints `Killed`; `ps -A` unsupported; `/system/bin/resolve-activity` absent; `adb_shell` raw `reboot` hangs; use `tools/adb reboot` |

Not stored in this repo: device serial, SSID, LAN address, ISP domain, MAC addresses, host paths. The raw backup snapshot in `backup/` (gitignored) has the serial and settings.

### Root caveats specific to this firmware

- `root.sh` may report `Failed after 3 attempts` with rc=1 while root is actually live. In the tested run, attempt 1 hit a watchdog reboot (`ro.boot.bootreason=wdt`), attempt 2 reached `[ROOT] uid=0 daemon` and `[su] mounted /system/xbin/su`, then the transport dropped; `root.sh` counted attempt 2 as failed. Root was verified independently with `su -c id` → `uid=0`.
- Root is in-memory only. A reboot removes `su` (`/system/xbin/su: not found`, confirmed in `docs/logs/final_state.txt`). Persistent state is package/component/HOME/VPN state in `/data`. `/data/local/tmp/gl/` keeps `ghostlock_root`, `post_root.sh`, `post_root.tar`, `run.log` so root can be re-run without re-pushing.
- Live root flips SELinux to Permissive; the flip does not survive a reboot.
- Never flash, downgrade, or write preloader / LK / TEE / boot / recovery on this device.

## Artifact hashes

Hashes of the deliverables and the tooling actually used. MD5 is used because some tooling (and the device's `md5sum`) only speaks MD5; SHA-256 is given where it was recorded.

| Artifact | Size | Hash | Notes |
|---|---|---|---|
| altvOS 0.5.0 debug APK (final, incl. Home Screen editor) | 28,666,152 B | md5 `12da9b22c2150fbf81e7c50a17c8f613` | Built from `bd0e766` + `3f35ef3` + `30baf67` + `5196de2`; installed on device at `/data/app/com.altvos-2/base.apk` (installed 2026-12-26 14:02). `versionCode=7 minSdk=25 targetSdk=35 versionName=0.5.0`. |
| altvOS 0.5.0 debug APK (previous build) | 28,665,256 B | md5 `3a5d09df2066bd6001da7b867e0277ce` | Built from `bd0e766` + `3f35ef3` + `30baf67`; superseded by `12da9b22c2150fbf81e7c50a17c8f613`; hash recorded in `docs/logs/final_state.txt` (captured before the Home Screen fix). |
| altvOS 0.5.0 debug APK (intermediate) | 14,867,696 B | md5 `d24529c684fe30e8eded81a0e3524191` | The 12:48 build in `docs/logs/altvos_install_050.txt`; replaced at 13:43 by the final rebuild. Same versionCode/versionName. Do not ship this one. |
| DNS Shield APK | 45,647 B | md5 `d736c9b010c5c5efcadf25f7f578a0b0` | `apps/dnsshield/build/dns-shield.apk`; `versionCode=1 versionName=1.0.0`, minSdk/targetSdk 25, debug-signed. On device `versionName=1.0.0`. |
| `backup/disabled_by_me.txt` | 44 lines | md5 `9fa414a214de536b41b993b33e9d73f4` | State file for `restore.sh`; must stay at 44 entries. |
| GhostLock exploit `ghostlock_root` | 296,316 B | md5 `f0b898b1a3d3f059adf3507c9de6f734` | `refs/ghostlock44/build/ghostlock_root`; same md5 on device at `/data/local/tmp/gl/ghostlock_root`. Built for `mantis-NS6711.5908`. |
| `root/post_root.sh` (tracked, scrubbed) | — | md5 `9c6af19a32d75c40e5b02d5da6197468`, sha256 `47bcb270222c15c5256a45e0851b6211e3ab5b9cfff2d244ea009c9ccad2b0ff` | Payload after host-specific strings were replaced. Not byte-identical to the copy pushed during the original run. |
| `refs/ghostlock44/post_root.sh` | — | md5 `bc42c19484d78f1c8aa96138cdaf194b`, sha256 `9e9607ac4ae7e59c37c1b2a2c04498ff2cacd29ddcc526470088cf06291aa853` | The unscrubbed original inside `refs/ghostlock44/post_root.tar` (md5 `336d8ebcd7edf58fa3694111254eb68b4f910fb9d491964df65ff99416fd5bdd`). |
| `post_root.tar` on device | — | md5 `ea076708cf77cb94f4981b06c92f4c50` | The tar actually pushed during the original run into `/data/local/tmp/gl/post_root.tar`. The local `refs/` tar above was repacked later, so its md5 differs. |
| gathin launcher APK (`com.gathin.tvhome` 2.1) | — | md5 `4cdd10c25a8c98ea55e4c9ceaa943163` | Uninstalled from the device 2026-12-26 (`pm uninstall com.gathin.tvhome` → `Success`); was the old first-build HOME that reappeared when altVOS exited. Kept locally at `fire-tv-cleanup/launcher/app/build/outputs/apk/release/app-release.apk` for reinstall only; not required for the final state. |
| GhostLock 4.4 checkout | — | upstream pin `c54a068`; `VERSION` reads `1.3.0` | `refs/ghostlock44/` (untracked). |

`refs/` is fetched separately and is not in git; the hash table is the reference for verifying a fresh build.

## What stays out of the repo

- Serial, SSID, LAN IP, ISP domain, MAC addresses, host usernames/paths.
- The raw `backup/` snapshot (serial, SSID, settings) and raw `logs/` tree.
- `fire-tv-cleanup/` and the gathin build (dirty working tree; experiment only).
