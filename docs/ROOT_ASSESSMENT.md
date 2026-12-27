# Root Assessment: fire-tv (mantis, Fire OS 6.7.1.1 / NS6711)

Status: executed and verified (phase 6 closed 2026-12-26). GhostLock 4.4 `mantis-NS6711.5908` root
is live: `/system/xbin/su -c id` → `uid=0(root) ... context=u:r:shell:s0` (attempt 2; attempt 1 hit a
watchdog reboot `ro.boot.bootreason=wdt`, attempt 2 landed). No preloader / LK / TEE / boot / recovery
partition was written; no downgrade; no firmware flashed. Root is in-memory only (a reboot drops `su`);
persistent effects are package/component/HOME/VPN state in `/data`, verified across a full reboot.

Post-root permanent state (verified after reboot 2026-12-26 ~13:5x):

- 44 packages disabled (`pm list packages -d | wc -l` = 44): 28 batch 1 + 13 approved batch 2 +
  3 from `post_root.sh`: `com.amazon.device.software.ota`, `com.amazon.device.software.ota.override`,
  `com.amazon.firehomestarter`; all 44 in `backup/disabled_by_me.txt`; `restore.sh --dry-run` OK.
- `com.amazon.tv.launcher/.ui.HomeActivity_vNext` + `com.amazon.firecard.deviceagent.session.PreBootReceiver`
  disabled (`pm disable --user 0` as root; survives reboot).
- `cmd package set-home-activity --user 0 com.altvos/.LauncherActivity` → `Success`;
  `cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME`
  → `com.altvos/.LauncherActivity`; HOME key stays on altvOS, no Amazon flash.
- Settings entry from altvOS opens `com.amazon.tv.launcher/.ui.MainSettingsActivity` (via the patched
  `DeviceSettings.systemSettings()`); BACK returns to altvOS.
- DNS Shield (`com.altvos.dnsshield`) survives reboot as always-on VPN (`always_on_vpn_app` set,
  lockdown off), tun0 CONNECTED, `ping doubleclick.net` → `127.0.0.1`, `ping google.com` resolves.
- What does NOT survive reboot: `su` / `ghostlock_root` (in-memory). State in `/data/local/tmp/gl/`
  (`ghostlock_root`, `post_root.sh`, `post_root.tar`) persists but must be re-run after a reboot if
  root is needed again.

## 1. Target fingerprint (refreshed 2026-12-26)

| Field | Value |
| --- | --- |
| Device | Fire TV Stick 4K 1st Gen (`AFTMM`, `mantis`) |
| Serial | `<device-serial>` |
| Fire OS | `6.7.1.1` (`NS6711` / build `NS6711`, fingerprint `.../NS6711/5908N`) |
| Incremental | `0011644900484` |
| Security patch | `2025-11-01` |
| Android | `7.1.2` / API 25 |
| Kernel | `4.4.120+` (`armv7l`) |
| SoC | MediaTek MT8695 (MT8695 + MT7668) |
| SELinux | Enforcing (`getenforce` from shell: Enforcing) |
| Verified boot | `ro.boot.verifiedbootstate=green`, `ro.boot.veritymode=eio` |
| Bootloader | Locked, stock |

> Note: the device was updated to NS6711 between the original assessment (6.2.6.8) and root work.
> The `mantis-NS6268.2315` profile is obsolete for this unit.

## 2. Current state before root (historical; final state is in the header and §7)

Reversible:

- 41 packages disabled (`pm disable-user --user 0`), all in `backup/disabled_by_me.txt`, `restore.sh --dry-run` OK.
  (Final count after root: 44, see §7 Phase 6.)
- Batch 2 (approved): Streaming Services (YouTube `com.amazon.firetv.youtube` excluded, kept enabled),
  Voice Assistant, Update Services; casting untouched. Batch 2 added 13 packages (28 → 41).
- `com.amazon.tv.launcher` package left enabled (Fire OS rule: it hosts Settings). Its home component is
  what post-root disables.
- `com.amazon.tv.settings.v2` untouched.
- altvOS 0.5.0 (versionCode 7, minSdk 25, md5 `d24529c684fe30e8eded81a0e3524191`) installed and running;
  centered app-icon popup removed (verified in `docs/screenshots/altvos_050_launcher.png`).
- gathin (`com.gathin.tvhome` 2.1, API-25 fix) installed; its accessibility redirect setting is `null`
  after the 0.5.0 install (Fire OS authorizer blocked the bind in any case).
- Without root, HOME goes to Amazon `com.amazon.tv.launcher/.ui.HomeActivity_vNext`.

## 3. Root leads: triage (updated)

| Lead | What it is | Applies to NS6711/5908? | Verdict |
| --- | --- | --- | --- |
| R0rt1z2/GhostLock `4.4` | Temporary in-memory kernel root via CVE-2026-43499 "IonStack" (`configfs-mm-reclaim-v1`). | YES, APPLICABLE. Profile `mantis-NS6711.5908` (`gl_profiles_embedded.h:1710`, `derived-untested`, `kernel_image_base=0xc0008000`, `kernel_size=12767232`, `selinux_enforcing=0xc0c5bbfc`, `mem_map=0xc0c54bc0`, `pfn_offset=0xc0b46084`). `--check-profile` rc=0. | Chosen path, executed phase 5. No preloader/downgrade needed. XDA report: worked 1st attempt (~30 s); wireless ADB has lower success than USB. |
| GhostLock `4.14` | `kara` (Fire TV Stick 4K Max) on 4.14 kernels. | No. | Not applicable. |
| GhostLock-sheldon | Fork for `sheldon`/Fire OS 7. | No. | Not applicable. |
| Delitants/firetv-mantis-standalone | Exec-only temp root, one attempt per boot, build-locked to NS6711/0011644900484. | Yes by build, but no `su`. | Not used; GhostLock is strictly better. |
| saisarathbb/firetv-clean-root | Launcher + debloat tooling (`cmd package set-home-activity`) pairing with GhostLock. | Downstream only. | Reference for preferred-home state. |
| kamakiri bootrom unlock | Physical bootrom short → unlock → TWRP → root/custom ROM. | Depends on unit. | Permanent path; highest physical risk. Not attempted. |

### 3.1 GhostLock 4.4 `mantis` profile detail (current build)

```
.target = "mantis-NS6711.5908"
.verification = "derived-untested"
.match_product = "mantis"
.match_incremental = "0011644900484"
.match_kernel_release = "4.4.120+"
.match_machine = "armv7l"
.exploit_path = "configfs-mm-reclaim-v1"
.kernel_image_base = 0xc0008000
.kernel_size = 12767232
```

- `--check-profile` on device returned rc=0 (`docs/logs/gl_check.txt`): product `mantis` / model `AFTMM` /
  fingerprint `.../NS6711/5908N` / incremental `0011644900484` / kernel `4.4.120+ armv7l` all matched.
- Built binary: `refs/ghostlock44/build/ghostlock_root`, 296,316 bytes, md5 `f0b898b1a3d3f059adf3507c9de6f734`,
  sha256 `c8bf120709e08f0dff85a5152c8b01b81203d834ed07a48a97f95ab233254992`.
- Built with NDK r27d (host default); no preloader, no downgrade artifacts, no firmware writes.
- Root is in-memory only; a reboot drops it. Persistent effects are package/component/preferred-home
  state only (`pm disable*`, `cmd package set-home-activity`).

## 4. The permanent path: kamakiri bootloader unlock (not attempted)

- Physical: open case, short bootrom test point, FireISO + kamakiri, unlock, TWRP, root/ROM.
- No working USBDL recovery on mantis; firmware partitions must never be written from a root shell.
- Not needed for the HOME fix; kept as the only route to persistent root / custom ROM.

## 5. Custom OS options

| Option | Source | State | Notes |
| --- | --- | --- | --- |
| Debloated Fire OS 6.7.1.1 + altvOS 0.5.0 (current) | ours | Working | Reversible, keeps streaming apps + casting. |
| LineageOS 14.1 unofficial for mantis | `r0rt1z2-releases/LineageOS_mantis` | Requires unlock + TWRP | Loses Fire OS apps/ecosystem. |
| LineageOS-Revived (mt8695) | `Lost-Entrepreneur439/mt8695-releases` | Requires unlock + TWRP | Alexa voice broken, some BT audio broken, SELinux permissive. |
| LibreELEC / CoreELEC | — | No mantis build | Not an option. |

## 6. Ask-first categories (batch 2, approved and executed)

Batch 2 was approved for Streaming Services, Voice Assistant and Update Services only.

- Disabled (13): `com.amazon.avod`, `com.amazon.bueller.music`, `com.amazon.bueller.photos`,
  `com.amazon.aria`, `com.amazon.avls.experience`, `com.amazon.alexa.externalmediaplayer.fireos`,
  `com.amazon.avl.ftv`, `com.amazon.tv.forcedotaupdater.v2`, `com.amazon.tv.easyupgrade`,
  `com.amazon.dcp`, `com.amazon.device.bluetoothdfu`, `com.aot.filelinked`, `com.esaba.downloader`.
- Excluded on purpose: `com.amazon.firetv.youtube` (kept enabled); casting (`com.amazon.cast.sink`,
  `com.amazon.awvflingreceiver`, `com.amazon.communication.discovery`, `com.amazon.autopairservice`);
  TTS engines (`com.ivona.orchestrator`, `com.ivona.tts.oem`, `com.svox.pico`); `com.amazon.ale`
  was already off in batch 1.
- OTA remains frozen on 6.7.1.1 (good for root; no future security patches).

## 7. Execution record: GhostLock 4.4 `mantis` (complete)

### Phase 0: Gates (closed)
- XDA report: GhostLock 4.4 on NS6711/0011644900484 with `mantis` profile succeeds (~30 s, 1st attempt);
  no USBDL recovery on mantis. No preloader/LK/TEE/boot/recovery flash, no downgrade.

### Phase 1: Host build (done)
- `refs/ghostlock44/build/ghostlock_root` built (NDK r27d), pushed + md5 verified via `tools/adb_shim.py push`
  (base64 chunked push rewrite; works for all sizes).

### Phase 2: Profile gate (passed)
- `jobs/gl_check.py` → `docs/logs/gl_check.txt` rc=0; `--check-profile` rc=0.

### Phase 3: Host simulation (passed)
- `tools/adb_fake.py` + `root.sh` dry run: `post_root.sh exited with status 0`, `SIM_RC=0`.
- `refs/ghostlock44/post_root.tar` (sha256 `624b5df89afa63737d79156a7cb6bbbecfb041b04180b20e46ae99e5ba9258c6`);
  `post_root.sh` (sha256 `a0e7e4a25a54cd9f8ae6b245e806519af9880726c2be6711a23232e4d50e3fce`).

### Phase 4–5: Real run (done, attempt 2)
- Job: `jobs/root_run.py` via `./launch_job.sh root_run /bin/zsh <repo>/run_job.sh root_run`.
- Attempt 1 caused a watchdog reboot (`ro.boot.bootreason=wdt`); attempt 2 got uid 0.
- Root confirmed live in memory: `/system/xbin/su -c id` → uid=0(root) context `u:r:shell:s0`;
  `ghostlock_root` running; `/data/local/tmp/gl/` holds `ghostlock_root`
  (md5 `f0b898b1a3d3f059adf3507c9de6f734`), `post_root.sh`, `post_root.tar`
  (md5 `ea076708cf77cb94f4981b06c92f4c50`), `run.log`.
- `post_root.sh` (as uid 0 via `ghostlock_root --exec`) ran identity, `set-home-activity`,
  resolve-activity, disabled Amazon home components + `com.amazon.firehomestarter` + OTA
  (`com.amazon.device.software.ota`, `.override`), re-checked disabled packages + altvOS, ran HOME
  tests and screenshots.
- Gotcha: `pm disable-user --user 0 com.amazon.tv.launcher/.ui.HomeActivity_vNext` from shell was
  blocked/ineffective; `pm disable --user 0 <component>` as root worked and is what persists
  (`disabledComponents`: `HomeActivity_vNext` + `PreBootReceiver`).

### Phase 6: Verify (done)
- uid 0: yes. `cmd package set-home-activity --user 0 com.altvos/.LauncherActivity` → `Success`.
- `cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME`
  → `com.altvos/.LauncherActivity`; `dumpsys window` focus stays on `com.altvos/com.altvos.LauncherActivity`
  at +2/+4/+7 s after HOME; no Amazon flash.
- Settings: `am start -n com.amazon.tv.launcher/.ui.MainSettingsActivity` renders in 158 ms; altvOS's own
  Settings rows were pointed at it (`DeviceSettings.systemSettings()`); BACK returns to altvOS.
- Reboot: `./tools/adb_shim.py reboot` → boot_completed=1, focus altvOS, 44 disabled, `disabledComponents`
  still holds `HomeActivity_vNext`, resolve → altvOS, HOME key still altvOS, `MainSettingsActivity` opens
  and BACK returns; DNS Shield VPN re-established as always-on VPN (network 100, tun0) and blocks
  `doubleclick.net` → `127.0.0.1` while `google.com` resolves; glass runtime intact
  (`docs/screenshots/ui_050_after_reboot.png`). Post-reboot `su` is gone (expected; in-memory root).
- Screenshots: `docs/screenshots/altvos_050_launcher.png` (HOME), `docs/screenshots/ui_050_scrolled.png` (scrolled grid, frosted
  wallpaper + glass dock lens), `docs/screenshots/ui_050_after_reboot.png`.
- Modded TV app swap stays blocked until `<modded-tv-apps-dir>` is populated (still empty).

## 8. Forbidden list (unchanged)

- No writes to preloader, LK, TEE, boot, recovery, or system partitions.
- No firmware re-flash, no downgrade, no bootloader-relock experiments.
- No package uninstalls; disables only, all recorded in `backup/disabled_by_me.txt`.
