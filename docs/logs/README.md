# Curated logs

Scrubbed extracts from the original run (2026-12-25/26) against one Fire TV Stick 4K (`mantis` / AFTMM, Fire OS 6.7.1.1). The raw `logs/` directory carried the device serial, Wi-Fi SSID, LAN address, ISP domain and host paths, so it was deleted after curation; these files are the shipped record. Everything here has those replaced:

| Raw value | Replacement |
|---|---|
| device serial | *(dropped)* |
| LAN IP / `/24` | `<fire-tv-ip>` |
| ISP search domain | `<isp-domain>` |
| host checkout path | `<repo>` (screenshots kept in `docs/screenshots/<name>.png`) |

The raw one-off `logs/root_run/run.log` (a base64 tar of a single attempt) is not included; `root_run.txt` and `root_run_root_sh.txt` carry the same content in plain text.

## Index

| File | What it is | Read it with |
|---|---|---|
| `debloat_batch1.txt` | `jobs/debloat_batch1.py` output: 24 "safe" + 4 protected-probe packages disabled → `disabled now (28)`, state file 28 entries. Also the pre-root HOME-key probe (gathin accessibility redirect took focus back then; that route is closed on this firmware). | Working batch 1 = 28 packages. Screenshot lines were re-rooted to `logs/…`. |
| `debloat_batch2.txt` | `jobs/debloat_batch2.py` output after `--approve-batch2`: `disabled before: 28`; STREAMING 8 (including YouTube at this point), VOICE 2 + `[absent] com.amazon.alexashopping`, UPDATE 3 `refused` (`SecurityException: Cannot disable a protected package: …`) + 4 disabled → `disabled now (42)`; summary `disabled: 14 … refused: 3`; Wi-Fi line shows the LAN address (scrubbed). | 14 newly disabled, of which YouTube was immediately re-enabled → 13 retained. The 3 refused OTA-family packages were later disabled by `root/post_root.sh` as uid 0. `refused: 3` and `absent: 1` are expected, not errors. |
| `reenable_youtube.txt` | `jobs/reenable_youtube.py`: YouTube `new state: enabled`, `disabled_count= 41`. | 28 + 13 = 41 after YouTube rollback. |
| `restore_dryrun_28_stale.txt` | `restore.sh --dry-run` from when the state file still had 28 entries. | Kept for provenance only. The current dry-run is `restore_dryrun_44.txt`. Do not read this as the final count. |
| `restore_dryrun_44.txt` | Fresh `restore.sh --dry-run` (re-captured while writing this bundle): `Targets: 44 package(s)`, every line `(currently: disabled)`, rc=0. | Current state file covers all 44 disabled packages. |
| `gl_check.txt` | `jobs/gl_check.py` read-only gate before rooting: `profile=<built-in> target=mantis-NS6711.5908 verification=derived-untested exploit_path=configfs-mm-reclaim-v1`, `CHECK_RC=0`; HOME candidate list (Amazon priority 950, firehomestarter 1, altvOS 0, gathin 0, FallbackHome -1000); live states then: altvOS 0.4.4 (versionCode 6), 41 disabled, `== ready`. | Pre-root snapshot; altvOS was upgraded to 0.5.0 (versionCode 7) afterwards. |
| `health_check_preroot_41.txt` | `jobs/health_check.py` mid-run: uptime, Wi-Fi network 100 `VALIDATED`, 41 disabled, crash/ANR scan, focus on Amazon HOME. `Domains:` in the network line is replaced with `<isp-domain>`; signal strength etc. kept. | Pre-root, before the HOME fix. `focus` and `HOME test` still show `HomeActivity_vNext`. |
| `altvos_build.txt` | `tools/build_altvos.sh` output for the 0.5.0 patch tree: `BUILD SUCCESSFUL in 39s`, `BUILD_RC=0`. | The script always exits 0; `BUILD_RC=0` is the success criterion. Host path re-rooted to `<repo>`. |
| `altvos_install_050.txt` | `jobs/altvos_install_050.py` at 12:48: pushed a 14,867,696-byte 0.5.0 debug APK (md5 `d24529c684fe30e8eded81a0e3524191`, 303 chunks), installed `versionCode=7 minSdk=25 targetSdk=35 versionName=0.5.0`, `LauncherActivity` focused and stable at +10 s; HOME key still fell back to Amazon (expected before the root HOME fix). | This is the intermediate 0.5.0 build. See the note below on the two APK hashes. |
| `root_run.txt` | `jobs/root_run.py` output wrapping `root.sh post_root.tar 3`: `root.sh rc=1 elapsed=190.5s`, attempts 1–3, `Attempt 1 failed: the device went offline` (watchdog reboot), attempt 2 reached `[ROOT] uid=0 daemon pid=7396`, `[perm] enforcing 1->0`, `[su] mounted /system/xbin/su`, then `Attempt 2 failed: the device went offline`; `Failed after 3 attempts`. Trailing `pull /data/local/tmp/gl/run.log`, `pull /data/local/tmp/post_root`, `state device`, `DONE`. Device line scrubbed. | rc=1 does not mean root failed. `root.sh` decides an attempt failed when the transport drops, but attempt 2 had already flipped credentials and started the uid=0 daemon before the drop. `reproduce.py` verifies root by polling `su -c id` for `uid=0`, not by `root.sh`'s exit code. |
| `root_run_root_sh.txt` | Raw stdout of `root.sh` (same text as the `--- root.sh stdout ---` block of `root_run.txt`). | Same caveat as above. |
| `root_run_snap_before_disabled.txt` | `pm list packages -d` snapshot taken inside the root run: 43 entries. | 41 + `com.amazon.device.software.ota` + `.override` (the two OTA packages root had just disabled); `com.amazon.firehomestarter` was added right after, giving 44. |
| `root_run_snap_before_resolve.txt`, `root_run_snap_after_resolve.txt`, `root_run_snap_start_altvos.txt`, `root_run_snap_start_settings.txt` | Post-root snapshot fragments from 12:53–12:54: explicit `am start -n com.altvos/.LauncherActivity` → `Status: ok` / `Activity: com.altvos/.LauncherActivity`; `resolve-activity` still listing Amazon `HomeActivity_vNext` (now `enabled=false`) as preferred; `cmd package resolve-activity` printed `Segmentation fault` inside the settings probe. | Stale, not final. This snapshot predates the `set-home-activity` + HOME-key verification. The preferred activity was switched afterwards and confirmed across a full reboot; `final_state.txt` is authoritative. The `Segmentation fault` line comes from `cmd package resolve-activity` (a different path from `am start`, which succeeded). |
| `final_state.txt` | Fresh read-only probe captured while assembling this bundle: identity (`mantis`/`AFTMM`/`NS6711`/`0011644900484`/`2025-11-01`/API 25/7.1.2), 44 disabled, HOME resolve → `com.altvos/.LauncherActivity` (`isDefault=true`), `disabledComponents` = `HomeActivity_vNext` + `PreBootReceiver`, secure `always_on_vpn_app=com.altvos.dnsshield` + `lockdown=0`, YouTube `enabled=1`, altvOS `versionCode=7 minSdk=25 targetSdk=35`, on-device APK `3a5d09df2066bd6001da7b867e0277ce` (28,665,256 B), DNS Shield `1.0.0`, default network 101 with VPN network 100 on `tun0` `VALIDATED`, `ping doubleclick.net` → `127.0.0.1`, `ping google.com` → real address, `su` absent after reboot. | The current verified state. `dumpsys connectivity` was filtered to VPN/default-network lines only; no Wi-Fi `Domains:` field is captured. |

## altvOS 0.5.0 APK hashes

- `12da9b22c2150fbf81e7c50a17c8f613`: 28,666,152 bytes, the current 0.5.0 debug APK (patch commits `3f35ef3` + `30baf67` + `5196de2`). Installed at `/data/app/com.altvos-2/base.apk`.
- `3a5d09df2066bd6001da7b867e0277ce`: 28,665,256 bytes, the 0.5.0 debug APK built with `3f35ef3` + `30baf67` (13:42); was installed at `/data/app/com.altvos-1/base.apk` when `final_state.txt` was captured, superseded by the Home Screen fix build.
- `d24529c684fe30e8eded81a0e3524191`: 14,867,696 bytes, the intermediate 0.5.0 build that `altvos_install_050.txt` pushed at 12:48. It was replaced by a later `pm install -r` of the rebuilt APK (13:43). Same `versionCode=7` / `versionName=0.5.0`; different size because the Rust/native payload changed between builds.

Both report `versionCode=7 minSdk=25 targetSdk=35 versionName=0.5.0`. Only the 28.6 MB artifact is the deliverable.

## What is not here

No raw log in this directory was edited beyond the substitutions in the table above. The raw `logs/` tree was deleted after curation; the `backup/` snapshot stays out of git (it carries serial, SSID and settings). Curated UI captures live in `docs/screenshots/`.
