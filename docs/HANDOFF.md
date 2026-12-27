# Fire TV workspace: handoff and where to pick up

Snapshot updated 2026-12-26 ~14:45. GhostLock root executed, HOME fix + DNS Shield verified across a full reboot; altvOS Home Screen editor (`5196de2`) built, installed and verified on device.

## 0. One-line state

- Device `fire-tv` (<fire-tv-ip>:5555) is on Fire OS 6.7.1.1 (`NS6711`/`5908`, incremental `0011644900484`, patch `2025-11-01`); debloated, with 44 packages disabled (28 batch 1 + 13 approved batch 2 + 3 from `post_root.sh`: `com.amazon.device.software.ota`, `.override`, `com.amazon.firehomestarter`), all reversible via `backup/disabled_by_me.txt` + `restore.sh`.
- `altvOS` 0.5.0 (versionCode 7, API-25 port, local patches `3f35ef3` + `30baf67` + `5196de2` on upstream `bd0e766`) is the default HOME; md5 `12da9b22c2150fbf81e7c50a17c8f613` (28,666,152 B; installed at `/data/app/com.altvos-2/base.apk`). Centered hero app-icon popup removed; scrolled grid keeps frosted wallpaper + glass dock lens (`30baf67`); Settings opens `com.amazon.tv.launcher/.ui.MainSettingsActivity`; Apps → Home Screen is an in-launcher app editor (`5196de2`) since Fire OS 6 resolves `ACTION_HOME_SETTINGS` to a dead `CTSDummyIntentHandler` stub.
- gathin (`com.gathin.tvhome` 2.1, API-25 PhotoDream fix md5 `4cdd10c25a8c98ea55e4c9ceaa943163`) was uninstalled on 2026-12-26 (`pm uninstall com.gathin.tvhome` → `Success`). It was the old first-build launcher that popped up whenever altVOS exited. `pm path com.gathin.tvhome` → empty; HOME candidates now only `com.altvos/.LauncherActivity` (`isDefault=true`) + `com.amazon.tv.settings.v2/.system.FallbackHome`; `am force-stop com.altvos` + HOME key returns to altVOS. APK kept locally in `fire-tv-cleanup/launcher/app/build/outputs/apk/release/app-release.apk` for reinstall only.
- HOME fix persists: `HomeActivity_vNext` + `PreBootReceiver` disabled, `set-home-activity` → `com.altvos/.LauncherActivity`, resolve → altvOS, HOME key stays on altvOS with no Amazon flash (verified after reboot).
- Root: GhostLock 4.4 `mantis-NS6711.5908` succeeded (attempt 2; attempt 1 hit a watchdog reboot). Root is in-memory (`su` lost on reboot); persistent effects = package/component/HOME/VPN state in `/data`. Artifacts remain at `/data/local/tmp/gl/` (`ghostlock_root` md5 `f0b898b1a3d3f059adf3507c9de6f734`, `post_root.tar` md5 `ea076708cf77cb94f4981b06c92f4c50`); re-run `root.sh` if root is needed again.
- DNS Shield `com.altvos.dnsshield` 1.0.0 (own `VpnService` DNS filter, md5 `d736c9b010c5c5efcadf25f7f578a0b0`) live + always-on VPN; survives reboot, auto-restarts; blocks `doubleclick.net` → `127.0.0.1` while `google.com` resolves. AdGuard TV was uninstalled and cleaned up; never reinstall it.
- `<modded-tv-apps-dir>` is empty; modded TV app swap waits until it is populated AND root is double-checked (root now is).

## 1. Guardrails (do not break these)

- Disable packages only (`pm disable-user --user 0 <pkg>`); never uninstall. Every disabled package appended to `backup/disabled_by_me.txt` so `restore.sh` re-enables everything.
- Batch 2 was approved for Streaming Services, Voice Assistant, Update Services only. YouTube (`com.amazon.firetv.youtube`) is excluded (kept enabled). Casting untouched. No further batch without approval.
- Root: no preloader / LK / TEE / boot / recovery flash, no downgrade, no firmware write. Temp root is in-memory only; persistent state = package/component disables + preferred-home.
- Target is the Fire TV at `<fire-tv-ip>:5555`, not any other device on the LAN.
- Fire TV cleanup rules: leave `com.amazon.tv.launcher` package enabled (`fire-tv-cleanup/README.md` lines 95–127: Fire OS ignores default-home, the launcher hosts Settings, and disabling it locks you out of Settings). Post-root disables only its home components, keeps package enabled, leaves `com.amazon.tv.settings.v2` untouched. altvOS is primary home.

## 2. Device identity

| Field | Value |
|---|---|
| Model | Fire TV Stick 4K 1st Gen (`AFTMM` / `mantis`) |
| Serial | `<device-serial>` |
| Fire OS | 6.7.1.1 (`NS6711` / build `5908`), incremental `0011644900484` |
| Android | 7.1.2 / SDK 25, kernel `4.4.120+` armv7l, patch `2025-11-01` |
| Security | SELinux Enforcing at boot; live in-memory root flips `getenforce` → Permissive (reverts on reboot); `verifiedbootstate=green`, `veritymode=eio`; SoC MT8695 (MT8695 + MT7668) |
| Baseline | 190 packages, 0 disabled before cleanup; `/data` free ~2,025,168 KB (backup captured on 6.2.6.8) |
| Transport | `adb_shell` (0.4.4) in `<repo>/.venv` via `<fire-tv-ip>:5555` |

## 3. Current device state (~12:55)

### Packages
- 44 packages disabled, listed in `backup/disabled_by_me.txt` (44 lines, md5 `9fa414a214de536b41b993b33e9d73f4`); `pm list packages -d | wc -l` = 44; `restore.sh --dry-run` OK. Confirmed still 44 after reboot.
- Batch 1 (28): see `docs/logs/debloat_batch1.txt`. Batch 2 (13): `com.amazon.avod`, `com.amazon.bueller.music`, `com.amazon.bueller.photos`, `com.amazon.aria`, `com.amazon.avls.experience`, `com.amazon.alexa.externalmediaplayer.fireos`, `com.amazon.avl.ftv`, `com.amazon.tv.forcedotaupdater.v2`, `com.amazon.tv.easyupgrade`, `com.amazon.dcp`, `com.amazon.device.bluetoothdfu`, `com.aot.filelinked`, `com.esaba.downloader`.
- Root post-script added 3 more (now in `disabled_by_me.txt`): `com.amazon.device.software.ota`, `com.amazon.device.software.ota.override`, `com.amazon.firehomestarter`. OTA is now fully frozen on NS6711.
- The four "protected" metrics/log packages disabled fine on Fire OS 6. Fire OS shell protection is `ControlProtectedPackagesCallback.shouldProtectPackage`: system app + listed in `/data/system/PackageManagerDenyList` + caller uid 2000 only.

### altvOS (default HOME)
- Package `com.altvos`, activity `com.altvos.LauncherActivity`.
- versionName `0.5.0`, versionCode `7`, minSdk `25`, targetSdk `35`; latest install 2026-12-26 14:02 via `pm install -r` from `/data/local/tmp/altvos-new.apk` (`/data/app/com.altvos-2/base.apk`).
- APK: `refs/altVOS/app/build/outputs/apk/debug/altvOS-armeabi-v7a-0.5.0-debug.apk`
  28,666,152 bytes, md5 `12da9b22c2150fbf81e7c50a17c8f613` (rebuilt with `5196de2`). Earlier build with `30baf67` was 28,665,256 bytes, md5 `3a5d09df2066bd6001da7b867e0277ce`.
- Source: `origin/main` at `bd0e766`, local patch commits `3f35ef3` ("local: Fire OS 6 (API 25) compat, Shelf IO compat, UI glass/motion tuning"), `30baf67` ("local: persistent dock glass on scroll, soft-wall frosted backdrop, launcher settings entry") and `5196de2` ("local: fix Home Screen app editor - replace dead HOME_SETTINGS intent with in-launcher page"). `local/044-patches` = `30baf67`; not pushed. Working tree clean.
- `5196de2` Home Screen editor (live, verified on device): Apps → Home Screen opens an in-app page listing every installed app with `On Home Screen` / `Hidden` from `LauncherActivity` `order` prefs (`!` = hidden); selecting a row toggles it through `hide_at`/`restore_at` and refreshes the page; tile appears/disappears in the launcher grid and survives launcher restart. Exported as `patches/altvos/0003-local-fix-Home-Screen-app-editor-replace-dead-HOME_SET.patch`. `SetupAssistant.java:125` still uses `Settings.ACTION_HOME_SETTINGS` on API < 29 (same dead stub; not patched, irrelevant on API 25 where it is already default HOME).
- `30baf67` UI/behavior changes (all live):
  - `ui/launcher.slint`: soft blurred wallpaper (`basic-soft-wall`) crossfades in fullscreen as the grid scrolls (`opacity: max(backdrop-soft, dimming)`); flat grey veil replaced by light glass wash (`#d4d7e078` light / `#100e1278` dark) + 152° diagonal sheen, both gated on `dimming`; focused caption only for `moving` or banner/settings tiles (no duplicate dark caption under plain tiles).
  - `ui/dock-es2.frag` + `src/android/glass/es2.rs`: new `softened` sampler (`TEXTURE2`, bound to `wall.soft_texture` with `art` fallback), frosted blend of crisp → soft wallpaper by dimming, 120/255 wash matching Slint + sheen, glint no longer fades with dimming (`focus = exp2(-86*dx*dx)`); `render_pass::<3>`.
  - `DeviceSettings.java`: `systemSettings()` helper opens `com.amazon.tv.launcher/.ui.MainSettingsActivity` (Fire OS 6 `Settings.ACTION_SETTINGS` trampolines back to HOME), stock intent kept as fallback; used by the "All Android settings" row and the fallback settings row.
- Screenshots: `docs/screenshots/altvos_050_launcher.png` (HOME, crisp wallpaper + dock glass), `docs/screenshots/ui_050_scrolled.png` (scrolled grid: frosted wallpaper, glass dock lens with rim/glint, clean captions), `docs/screenshots/ui_050_after_reboot.png` (post-reboot HOME).
- Launch explicitly: `am start -n com.altvos/com.altvos.LauncherActivity`.
- API-25 port notes (all local tree, committed in `3f35ef3`):
  - `minSdk`/`minimumAndroidApi = 25`; `Shelf.java` API-25 stream IO patch; adaptive-icon XMLs in `mipmap-anydpi-v26/`; native stays `nativeApiLevel = 26`.
  - API-25 symbol compat in `src/compat.rs` (`mallopt` no-op + `getrandom` syscall shim, `SYS_getrandom = 384`).
  - Rust edition 2024: `#[unsafe(no_mangle)]`, explicit `unsafe {}`; `libc 0.2.174`.
- Build: `tools/build_altvos.sh` (cargo target cache `refs/altvOS/target`, 1.7 GB). Script always exits 0; read `BUILD_RC=`, `BUILD SUCCESSFUL`, `BUILD FAILED` in `logs/altvos_build.log`. Last build: `BUILD_RC=0`, 3m10s.
- UI changes in 0.5.0 patch: removed centered hero app-icon `Image` + `Text` fallback from `ui/launcher.slint`; glass lift tuning in `ui/panel-es2.frag`; scroll 190ms / press 105ms / focus 165ms cubic-bezier(0.22,1,0.36,1) in `ui/settings.slint`; kept 280ms tint/lower-tint, 200ms tile motion, 220ms glint, 180ms clock focus, 200ms dock-emphasis, 300ms grid/pitch.
- Screenshots: `docs/screenshots/altvos_050_launcher.png` (popup gone).

### gathin launcher / redirect hook (historical; package uninstalled 2026-12-26)
- Package `com.gathin.tvhome` was removed from the device (`pm uninstall` → `Success`; `/data/app/com.gathin.tvhome-1/base.apk` of the installed v2.1 build gone). Everything below documents the experiment; do not reinstall unless deliberately rolling back.
- versionCode `3`, versionName `2.1`, minSdk `25`, targetSdk `29`; md5 `4cdd10c25a8c98ea55e4c9ceaa943163` (PhotoDream API-25 crash fix build); holds `WRITE_SECURE_SETTINGS`.
- Build: `fire-tv-cleanup/launcher/app/build/outputs/apk/release/app-release.apk` (release signed with debug key so `pm install -r` works; minify + shrinkResources on; `cruncherEnabled=false`; lint off; Java 17; AGP 8.5.2, compileSdk 34). Old v2.0 debug APK kept at `.../app/build/outputs/apk/debug/app-debug.apk` (8,654,067 B, versionCode 2/2.0) for reference.
- Uncommitted edits in `fire-tv-cleanup/launcher/` (`HomeRedirectService.java` +53 lines, `res/xml/home_redirect_service.xml` +2 lines, `app/build.gradle`):
  - `HomeRedirectService`: `openAltLauncher()` (explicit `com.altvos/com.altvos.LauncherActivity`, `resolveActivity` guard, `FLAG_ACTIVITY_NEW_TASK|FLAG_ACTIVITY_NO_ANIMATION`), `openLauncher()` falls back to `moveToFront()`/`MainActivity`; original `TYPE_WINDOW_STATE_CHANGED` watcher redirects Amazon `HomeActivity` to altvOS (2 s grace after `com.amazon.tv.settings`/`com.amazon.tv.quicksettings`); `onServiceConnected` opens launcher when `elapsedRealtime() < 3 min` (boot).
  - `home_redirect_service.xml`: added `android:canRequestFilterKeyEvents="true"` and `android:accessibilityFlags="flagRequestFilterKeyEvents"`; compiled into APK resource `res/ZB.xml` (`accessibilityFlags=0x20`, `canRequestFilterKeyEvents=true`).
  - `onKeyEvent(KeyEvent)` consumes `KEYCODE_HOME` (down+up) in the filter path; `setEnabled(ctx, on)` toggle; UI row `Use This Home Screen` calls it.
- Accessibility state is off (`enabled_accessibility_services='null'`, `accessibility_enabled='0'`, `dumpsys accessibility` → `services:{}`). Toggling ON persists the setting but the service never binds (see §4).
- Launch gathin UI explicitly: `am start -n com.gathin.tvhome/.MainActivity` (no longer installed).

### HOME behavior right now
- `cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME` → `com.altvos/.LauncherActivity` (`isDefault=true`).
- HOME key, `am force-stop com.altvos` + HOME, and BACK from altVOS root all stay in altVOS; `com.amazon.tv.launcher` package enabled with `HomeActivity_vNext` + `PreBootReceiver` disabled; only other HOME candidate is `FallbackHome`.
- Historical (pre-root, before gathin removal): physical HOME → Amazon `com.amazon.tv.launcher/.ui.HomeActivity_vNext` (priority 950), focused and stays; gathin popped up when altVOS exited.

## 4. The ~5 s Amazon-home flash: root cause and closed routes

### 4.1 Measured timeline (`home_probe7`, fresh logcat, when gathin a11y was still bound in an earlier session)

```
23:42:17.947 D/CustomHomeButtonHandler: getCustomHomeReceiver: package: 'com.altvos'
23:42:17.948 W/ContextImpl: ... FireTVKeyPolicyManager.sendHomePressedIntent ← handleHomeKeyInteractive ← handleShortPressOnHome ← PhoneWindowManager.handleShortPressOnHome (4x)
23:42:17.954 I/ActivityManager: START ... MAIN/HOME ... cmp=com.amazon.tv.launcher/.ui.HomeActivity_vNext from uid 1000
23:42:17.979 I/HomeActivity_vNext: Processing user Home key press
23:42:18.068 I/HomeRedirect: home screen: opening launcher
23:42:18.069 I/ActivityManager: START ... cmp=com.altvos/.LauncherActivity from uid 10167
23:42:18.072 W/ActivityManager: Activity start request from 10167 stopped
23:42:18.079 I/HomeRedirect: home screen: opening launcher        (duplicate a11y event)
23:42:18.085 I/ActivityManager: START ... com.altvos/.LauncherActivity from uid 10167
23:42:18.087 W/ActivityManager: Activity start request from 10167 stopped
23:42:18.115 I/ActivityManager: Displayed com.amazon.tv.launcher/.ui.HomeActivity_vNext: +152ms
23:42:23.035 I/ActivityManager: Displayed com.altvos/.LauncherActivity: +72ms
```

`uid 10167` = gathin; `uid 1000` = system_server.

### 4.2 Mechanism (confirmed from decompiled framework)

1. **InputDispatcher::notifyKey** ordering: `mPolicy->interceptKeyBeforeQueueing(...)` → if `mInputFilterEnabled` and not already `POLICY_FLAG_FILTERED`, `mPolicy->filterInputEvent(...)` (A11y `InputFilter`); a `false` return consumes the event until re-injected → then enqueue → `dispatchKeyLocked` → `mPolicy->interceptKeyBeforeDispatching(...)`.
2. **FireTVKeyPolicyManager.processKeyEventBeforeQueueing** (`fosservices`, `com/amazon/policy/keypolicymanager/FireTVKeyPolicyManager.java`): HOME returns 0 (not intercepted before queueing) on AFTMM; `handleHomeKey` only intercepts when `com.amazon.hardware.tv_screen` feature + non-Amazon remote + Bluetooth controllers activity running.
3. **PhoneWindowManager.interceptKeyBeforeDispatching** (HOME up) → `handleShortPressOnHome` (1250–1275) → `FireTVKeyPolicyManager.sendHomePressedIntent` → `handleShortPressOnHome` → `PhoneWindowManager.handleShortPressOnHome` → `launchHomeFromHotKey` (3056–3100) → `stopAppSwitches()` → AMS sets `mAppSwitchesAllowedTime = uptime + 5000`, `mDidAppSwitch = false`; then `startDockOrHome` (6108–6175) starts `mHomeIntent` (MAIN/HOME, 1404–1406, flags 270532608) via `ActivityManagerNative.getDefault().startActivityAsUser(..., -2)` from uid 1000 (allowed; sets `mDidAppSwitch = true`).
4. **Any background app's `startActivity(altvOS)`** (uid 10167 gathin) → `ActivityStarter` gate `checkAppSwitchAllowedLocked(...)` fails while window active (gathin lacks `STOP_APP_SWITCHES`; no vendor callback allows it) → logged `"Activity start request from 10167 stopped"`, queued in `mPendingActivityLaunches`; AMS handler msg 21 fires at +5000 ms → pending launch runs → altvOS displayed.
5. **AMS `checkAppSwitchAllowedLocked`** (10240–10291, real decompiled body): returns true only if `mAppSwitchesAllowedTime < uptime`, or caller holds `STOP_APP_SWITCHES` (source uid, or callingUid/callingPid when `callingUid != sourceUid`), or `VendorActivityManagerServiceCallback.callOnCheckAppSwitchAllowedLocked(sVendorCallbacks, callingUid)`; else logs `name + " request from " + sourceUid + " stopped"` and returns false. There is no `mDidAppSwitch` logic here.
   - `stopAppSwitches` (10240) sets timer + sends delayed handler msg 21 (5000 ms); `resumeAppSwitches` (~10260) zeroes the timer (requires `STOP_APP_SWITCHES`). `mDidAppSwitch` only lives in AMS 374/10248 and ActivityStarter 283–286.
6. **ActivityStarter gate** ~274–279 skips `checkAppSwitchAllowedLocked` when `stack.mResumedActivity.info.applicationInfo.uid == callingUid2`, else queues `PendingActivityLaunch`, returns 4. (`mDidAppSwitch` block at 283–286: a second *allowed* start clears `mAppSwitchesAllowedTime = 0`.)

### 4.3 Routes: final status (all closed for non-root)

| # | Route | Status |
|---|---|---|
| d | A11y filter key events: gathin consumes HOME in `onKeyEvent` | Closed at bind stage. Build + settings persist, but service never binds: `services:{}` for the whole 35 s window in `arm_filter_ui2`; one `avc denied { grant_amazon_permissions }` at `09:04:59.101`. AMS `readComponentNamesFromStringLocked` filters `mEnabledServices` via `VendorAccessibilityManagerServiceCallback.callShouldBlockProvider`; `shouldBlockProvider` requires valid Amazon cert / platform signature; gathin (untrusted_app data, debug cert, sig `[3e6f2e2b]` vs platform `[e627f73a]`) fails both. Shell and app-uid writes both filtered (`arm_filter_ui`, `arm_filter_ui2`). |
| — | Preferred-home / `cmd package set-home-activity` | Closed as ineffective. `home_probe3`: baseline `dumpsys package preferred` already had `com.altvos/.LauncherActivity` preferred for MAIN (all 5 home candidates in set); `set-home-activity --user 0 com.altvos/.LauncherActivity` prints `Success` rc=0 but resolve + physical HOME stay on Amazon `HomeActivity_vNext` through +8.4 s. Reason: `PackageManagerService.chooseBestActivity` (3929–3955) returns `query.get(0)` before consulting preferred activities whenever top two candidates differ in `priority`, `preferredOrder`, or `isDefault`; query priorities: Amazon `HomeActivity_vNext` 950, `com.amazon.firehomestarter/.HomeStarterActivity` 1, `com.altvos/.LauncherActivity` 0, gathin 0, FallbackHome -1000. `findPreferredActivity` (called 3949) only reached on a tie. |
| — | Manifest priority > 0 on altvOS/gathin HOME filter | Closed. `PackageManagerService.adjustPriority` (7856–7903): for non-privileged apps (`(applicationInfo.privateFlags & 8) == 0`) caps any `priority > 0` to 0, logging `"Non-privileged app; cap priority to 0"`; `PROTECTED_ACTIONS` (253, 489–493) = SEND/SENDTO/SEND_MULTIPLE/VIEW, MAIN not protected but moot. Only updated-system packages keep system-matched priority; altvOS/gathin are data apps. No vendor `resolveIntent` override: `VendorActivityStackSupervisorCallback` implementations (`Eve…`, `PerfStats…`) only override `callOnRestartActivity`; no `VendorPackageManagerServiceCallback.callResolveIntent` exists. |
| — | Per-component disable (`com.amazon.tv.launcher/.ui.HomeActivity_vNext`, `com.amazon.firehomestarter/.HomeStarterActivity`) | Closed from shell. `PackageManagerService.setEnabledSetting` (13736–13790): `if (uid == SHELL_UID)` (SHELL_UID=2000, line 287) and `className != null` → `throw new SecurityException("Shell cannot change component state for …")` (13762–13770). Only package-level enable/disable works from shell. No other unprivileged caller holds `CHANGE_COMPONENT_ENABLED_STATE`. |
| a | Get gathin task resumed first (`moveToFront`/`moveTaskToFront`) then start | Closed: `moveTaskToFrontLocked` runs its own `checkAppSwitchAllowedLocked(..., "Task to front")` (~8089) during the window, and gathin has no HOME trigger anymore (a11y unbound). No `"Task to front"` log lines ever seen. |
| b | `mDidAppSwitch`: second *allowed* start clears window | No lever: requires uid-1000/system start or resumed-activity's uid; nothing lets gathin start as/for those. `startActivityIntentSender` only clears `mAppSwitchesAllowedTime=0` when `stack.mResumedActivity.uid == Binder.getCallingUid()`. |
| c | `VendorActivityManagerServiceCallback.onCheckAppSwitchAllowedLocked` | Only subclass `OnResumeCallback` → `FireOSMetricsHelper.shouldLogInternalMetric` (internal-metrics classification, not an allowlist for gathin); not implemented as a bypass. Not actionable. |
| e | `performGlobalAction(GLOBAL_ACTION_HOME)` | Needs a bound a11y service (gathin unbound) and just re-injects HOME into the same path. Dead. |
| — | `CustomHomeButtonHandler` (`ACTION_CUSTOM_HOME`) | Closed: requires `com.amazon.metadata.CUSTOM_HOME` metadata + `signature|amazon` receiver permission; logcat `doesPackageHandleHome: 'com.altvos' = false`. |
| — | Vendor HOME hooks (`AmazonPhoneWindowManagerCallback.onStartDockOrHome`, `LauncherHijackPreventerActivityManagerServiceCallback`) | `onStartDockOrHome` callbacks are telemetry/logging only (read top component, log); `LauncherHijackPreventer…` only overrides `checkPermission(Context)` returning `ENABLE_KEYGUARD_FLAGS` when leanback, with no `onCheckAppSwitchAllowedLocked`/`callShouldBlockTaskToFront` override. Not a lever. |

### 4.4 Route (d) wiring: what was built (for reference)

- `AccessibilityManagerService` lines 1128/1783 gate filter-key: `(mRequestFilterKeyEvents && (info.capabilities & 8) != 0)`; `mRequestFilterKeyEvents = (info.flags & 32) != 0`. Service XML gets `canRequestFilterKeyEvents="true"` (capability 8) + `accessibilityFlags="flagRequestFilterKeyEvents"` (flag 0x20).
- `updateInputFilter` sets `FLAG_FEATURE_FILTER_KEY_EVENTS` and calls `WindowManagerService.setInputFilter(a11yInputFilter)` → `InputManagerService.setInputFilter` → `VendorInputManagerServiceCallback.callSetInputFilter` → `InputFilterInputManagerServiceCallback.setInputFilter` (fosservices, registered by `fosinit` `InputManagerModuleInit`): builds chained `ChainedInputFilterHost`, `filter.install(host)`, `nativeSetInputFilterEnabled(mPtr, true)`.
- Event flow: `InputDispatcher.notifyKey` → `filterInputEvent` → vendor callback chain → `AccessibilityInputFilter` → `AccessibilityManagerService.notifyKeyEvent` → `KeyEventDispatcher.notifyKeyEventLocked` → `IAccessibilityServiceClientWrapper` → `AccessibilityService.onKeyEvent`. Service returns true → `setOnKeyEventResult(true)` → dropped; false/timeout → re-injected with `POLICY_FLAG_FILTERED`.
- If gathin could bind, `onKeyEvent` would consume HOME down+up before `PhoneWindowManager.handleShortPressOnHome()` / `stopAppSwitches()` runs, and gathin's `startActivity(altvOS)` would succeed immediately (background starts aren't restricted on 7.1.2 without the window).
- Blocked at bind: see route (d) row above. Filter never installed.

## 5. Next actions (current state: root + HOME + DNS verified across reboot)

1. Root: GhostLock 4.4 succeeded on attempt 2 (uid 0, profile `mantis-NS6711.5908`); root is in-memory only, so after the reboot `su` is gone. `/data/local/tmp/gl/` artifacts remain; re-run `root.sh` if root is ever needed again.
2. Post-root verify (done and passed across reboot): uid 0 before reboot; `cmd package set-home-activity --user 0 com.altvos/.LauncherActivity` → `Success`; resolve → `com.altvos/.LauncherActivity`; `HomeActivity_vNext` + `PreBootReceiver` disabled (persist in `disabledComponents`); 44 disabled packages intact; HOME key stays on altvOS with no Amazon flash; `MainSettingsActivity` opens and BACK returns to altvOS; DNS Shield always-on VPN re-established (tun0 VALIDATED, `doubleclick.net` → `127.0.0.1`, `google.com` resolves); glass UI intact (`docs/screenshots/ui_050_after_reboot.png`).
3. Modded TV apps: `<modded-tv-apps-dir>` is empty; swap waits until the folder is populated (root is now double-checked).
4. Docs synced 2026-12-26 ~14:05 (`ROOT_ASSESSMENT.md`, `HANDOFF.md`, `FireKernel.md`); explainer promoted to root `README.md`.

## 6. Operational notes and gotchas

### Job / transport plumbing
- Shells without LAN access are blocked by macOS TCC; LAN-touching Python jobs can run directly from a shell that has it, or through launchd:
  `./launch_job.sh <label> /bin/zsh <repo>/run_job.sh <label>`
  then wait for `logs/<label>.rc` (`launch_job.sh` loops up to 1800×0.5 s; do not use `launchctl submit`; direct `adb` from launchd hung; keep the Python `adb_shell` pattern).
- `run_job.sh <label>` → `<repo>/.venv/bin/python jobs/<label>.py`, stdout → `logs/<label>.out`, stderr → `logs/<label>.err`, exit code → `logs/<label>.rc`.
- Use fresh job filenames; existing ones include `arm_filter_ui*.py`, `home_probe2..7.py`, `home_probe3.py`, `install_gathin_home.py`, `install_gathin_filter.py`, `debloat_batch1.py`, `health_check.py`, `restore_dryrun.py`, `altvos_explore1.py`, etc.
- Pushing files: `tools/adb_shim.py push` was rewritten to chunk base64 over shell (40 KB pieces, md5 checked), and it works for all sizes in ~1 s. Do NOT use `adb_shell`'s raw `push()` (times out at 60 s on the 14.8 MB APK). APK installs use the base64 part pattern in `jobs/altvos_install_050.py` (303 parts).
- Long device commands: helper pattern
  ```python
  def rlong(cmd, secs=120.0):
      out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
      if isinstance(out, bytes):
          out = out.decode('utf-8', 'replace')
      return out
  ```
  `adb_shell` 0.4.4 default transport timeout is 15 s and raises `TcpTimeoutException` on silent waits; pass 600–1500 s for slow steps. Detached `nohup`/`&` over adb shell is abandoned.
- `dumpsys window | grep -E "mCurrentFocus" | head -1` costs ~1.5 s per call, so account for it in timing math.
- `am start -W` can misleadingly report Amazon home resumed; trust focus dumps, logcat, screenshots.
- `run-as com.altvos cat /data/data/com.altvos/shared_prefs/*.xml` works (altvOS is a debug APK).
- `dumpsys package preferred` is the working preferred-activity dump (`pref`/`preferred`), not `preferred-activities`.

### Settings / accessibility quirks
- `settings put secure enabled_accessibility_services '<component>'` from shell is a silent no-op; `settings delete secure <key>` works (`Deleted 1 rows`, RC=0); `content insert` persists and fires AMS observer; `settings put secure accessibility_enabled 1` works; `settings get` missing key returns `'null'` without quotes; gathin holds `WRITE_SECURE_SETTINGS`; `run-as com.gathin.tvhome settings ...` fails `ACCESS_CONTENT_PROVIDERS_EXTERNALLY`.
- `dumpsys accessibility` shows `services:{}` when nothing bound; judge bind from `services:` being non-empty, not the setting string. (Old `jobs/arm_filter_ui.py` `bound` check was buggy; use `services_bound(dump)` from `arm_filter_ui2.py`.)
- `settings put secure enabled_accessibility_services ''` is a no-op; use delete. `am force-stop com.gathin.tvhome` did NOT clear the setting.
- `am startservice -n com.gathin.tvhome/.HomeRedirectService` → `Error: Requires permission android.permission.BIND_ACCESSIBILITY_SERVICE`, leaves stale `ServiceRecord` `app=null`, so do not use it as a bind test.
- Rollback for any a11y experiment: `settings delete secure enabled_accessibility_services` and `settings put secure accessibility_enabled 0`.
- Toggling ON is a no-op bind-wise: AMS filters the component through the authorizer (`services:{}`), so gathin's filter never installs.

### Device quirks
- `am start -a android.settings.SETTINGS` trampolines to HOME on Fire OS 6, so do not use it as an entry point. Real settings entry: `am start -n com.amazon.tv.launcher/.ui.MainSettingsActivity` (works; BACK returns to altvOS). altvOS's `DeviceSettings.systemSettings()` uses that component (fallback: `Settings.ACTION_SETTINGS`). `com.amazon.tv.settings.v2/.tv.preferences.PreferencesActivity` is denied to shell. `/system/bin/resolve-activity` does not exist on device; use `cmd package resolve-activity`.
- Post-debloat logcat noise (benign): `Unable to start service Intent { act=com.amazon.kso.blackbird.service.IBlackbirdService pkg=com.amazon.kso.blackbird } not found` and `… com.amazon.client.metrics.bind … not found`; `avc denied { see_home_task } ... amazon_policies`; `avc denied { find } for service=crashdetectorservice uid=10050`; `DeviceCapabilityServer-SerializationUtil`/`CSM-EndpointRegistry` huge JSON lines; scope logcat patterns tightly (`E/SELinux|A11yAuthorizer|ActivityManager.*START|Displayed|HomeRedirect|PreferredActivity|CustomHomeButtonHandler`).
- Home key path (when it reaches PhoneWindowManager) produces 4× `ContextImpl.sendBroadcast` stack warnings pointing at `FireTVKeyPolicyManager.sendHomePressedIntent:2268 ← handleHomeKeyInteractive:2233 ← handleShortPressOnHome:2744 ← PhoneWindowManager.handleShortPressOnHome:1558`.
- `/data/local/tmp` temp files cleaned after installs.
- `pm install -r` keeps the accessibility setting; still re-grant `WRITE_SECURE_SETTINGS` and re-check a11y state in the installer.

### Build environment
```zsh
export JAVA_HOME=/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home
export ANDROID_HOME=/opt/homebrew/share/android-commandlinetools
export ANDROID_SDK_ROOT="$ANDROID_HOME"
export PATH="$HOME/.cargo/bin:<repo>/tools/gradle-8.11.1/bin:<repo>/tools/ninja:$JAVA_HOME/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
```
- gradle 8.11.1 in `tools/`, NDK r27 `27.3.13750724` under `$ANDROID_HOME/ndk/`, toolchain `.../toolchains/llvm/prebuilt/darwin-x86_64/bin`.
- altvOS: `tools/build_altvos.sh` → check `logs/altvos_build.log` for `BUILD_RC=`, `BUILD SUCCESSFUL`, `BUILD FAILED` (script always exits 0).
- gathin: `cd fire-tv-cleanup/launcher && gradle --no-daemon --console=plain assembleRelease`.
- macOS `base64` decode: `base64 -D -i <in> -o <out>` (plain `-d` fails). zsh: `cat -A` invalid; use `cat -v` or `sed -n l`.
- `aapt2`/`apksigner` at `/opt/homebrew/share/android-commandlinetools/build-tools/35.0.0/` (`apksigner` needs `JAVA_HOME`); `aapt2 dump xmltree` on the altvOS APK produced no output; read the manifest source at `refs/altvOS/app/src/main/AndroidManifest.xml` (~76–105: `<queries>` includes SETTINGS/LEANBACK_LAUNCHER/LAUNCHER/HOME; `.LauncherActivity` exported, singleTask, landscape, LEANBACK_LAUNCHER + MAIN/HOME/DEFAULT filters).
- `refs/altvOS` has local commits on `origin/main` `bd0e766`: `3f35ef3` (API-25 port + UI glass/motion tuning), `30baf67` (persistent dock glass on scroll, soft-wall frosted backdrop, launcher settings entry) and `5196de2` (Home Screen editor). `local/044-patches` force-moved to `30baf67`; HEAD is `5196de2`; not pushed. `fire-tv-cleanup` gathin edits remain local dirty working tree; do not reset them.
- altvOS never drop minSdk 25: upstream main is minSdk 26 and will not install on Fire OS 6 (API 25).
- `com.amazon.tv.launcher` package stays enabled; post-root only disables components (`pm disable-user` on component strings may print errors; the script ignores them).
- `patches/altvos/*.patch` use a neutral `From:` header; `git am` on `bd0e766` gives the same tree as `5196de2` but different commit hashes than the local `refs/altVOS` commits.

### Decompiled framework cache (temp dir, may be wiped on reboot)
Host temp dir (default `/tmp/firetv-fw/`, overridable with `FIRE_TV_FW_DIR`):
- `services_real_out/`: authoritative jadx output for `services.jar` (3,194,649 B, md5 `3284de04960132a075bfa16ea0feb28a`). Key files/lines:
  - `.../pm/PackageManagerService.java`: `chooseBestActivity` 3929–3955 (priority shortcut), `resolveIntent` 3785–3850, `updateFlagsForResolve` 2835–2840, `queryIntentActivitiesInternal` 4200, `findPreferredActivity` 4035+, `findPersistentPreferredActivityLP` 3994, `addPersistentPreferredActivity` 13234, `replacePreferredActivity` 13072+, `setHomeActivity` 13679, `getHomeActivitiesAsUser` 13663, `getHomeFilter` 13656, `adjustPriority` 7856–7903 (non-privileged cap to 0), `PROTECTED_ACTIONS` 253/489–493, `addActivity` 7940, `setEnabledSetting` 13736–13790 (SHELL_UID=2000 at 287; shell component guard 13762–13770), `dump` preferred arg 14232/14414.
  - `.../pm/ProtectedPackages.java` (`isPackageStateProtected` = device/profile owner or vendor callback), `.../pm/VendorProtectedPackagesCallback.java`.
  - `.../am/ActivityManagerService.java`: `checkAppSwitchAllowedLocked`/`stopAppSwitches`/`resumeAppSwitches` 10240–10291; `moveTaskToFrontLocked` ~8015/8089; `startActivityIntentSender` ~3462–3466; `mDidAppSwitch` 374/10248.
  - `.../am/ActivityStarter.java`: gate ~274–279; `mDidAppSwitch`/`mAppSwitchesAllowedTime` 283–286.
  - `.../policy/PhoneWindowManager.java`: `handleShortPressOnHome` 1250–1275, `mHomeIntent` 1404–1406, `launchHomeFromHotKey` 3056–3100, `interceptKeyBeforeQueueing` 4887 (keypolicy call 4935), `startDockOrHome`/`goHome` 6108–6175.
  - `.../accessibility/AccessibilityManagerService.java`: `notifyKeyEvent` 560, `mRequestFilterKeyEvents` 1128/1783, `updateInputFilter` ~980–1005, `performGlobalAction` 2225.
  - `.../accessibility/KeyEventDispatcher.java`: `notifyKeyEventLocked` 47, `setOnKeyEventResult` 81, timeout 5 s, `removeReferenceToPendingEventLocked` 139.
- `fosservices_full_out/`: authoritative jadx output for `fosservices_fix.dex` (carved from `/system/framework/oat/arm/fosservices.odex`, offset 6448, 1,697,364 B; header fixed: SHA-1 over `[32:]` → `[12:32]`, adler32 LE into `[8:12]`). Contains:
  - `com/amazon/policy/keypolicymanager/FireTVKeyPolicyManager.java` (2476 lines): `processKeyEventBeforeQueueing` 681, `handleKeyEventBeforeQueueingImpl` ~820, `handleHomeKey` 1898, `handleHomeKeyInteractive` 1927, `sendHomePressedIntent` 1979, `handleShortPressOnHome` 2371, `startAppKeyService` 2421; also `CustomHomeButtonHandler.java`.
  - `com/amazon/android/internal/server/input/injector/InputFilterInputManagerServiceCallback.java`, `com/amazon/android/server/am/OnResumeCallback.java`, `com/amazon/launcherhijackpreventer/LauncherHijackPreventerActivityManagerServiceCallback.java`, `com/amazon/android/service/pm/ControlProtectedPackagesCallback.java`.
- `fosinit_out/`: `fosinit.dex` (carved from `fosinit.odex`, offset 6432, 70,336 B): `com/amazon/android/internal/server/input/injector/InputManagerModuleInit.java` (registers `InputFilterInputManagerServiceCallback`).
- Stale/older trees `services_out/`, `fosservices_out/`, `fosinit_out/` disagree in places; trust `services_real_out` and `fosservices_full_out`.
- `jadx` 1.5.7 on PATH; cannot open `.odex` directly (carve dex + fix header first). `fosservices.jar`/`fosinit.jar` on device are manifest-only stubs.
- `refs/` note: `ghostlock 4.14` local, `ghostlock 4.4` cloned; other root-lead repos per `ROOT_ASSESSMENT.md`.

## 7. File map

Workspace `<repo>`:
- `README.md`: main plain-language writeup (what this is, every exploit/primitive, root classification).
- `FireKernel.md`: workspace overview + docs links + launcher rows.
- `docs/ROOT_ASSESSMENT.md`: root assessment + execution record for NS6711 (§1–§8; §3 GhostLock `mantis-NS6711.5908`, §6 batch 2 outcome, §7 phases 0–6, §8 forbidden list).
- `refs/ghostlock44/`: GhostLock 4.4 source, `build/ghostlock_root`, `root.sh`, `post_root.tar` (payload `post_root.sh`), `tools/adb_fake.py` sim.
- `jobs/root_run.py`: LAN job: `root.sh post_root.tar 3` + pull `/data/local/tmp/gl/run.log` and `/data/local/tmp/post_root` to `logs/root_run/`.
- `jobs/gl_check.py`: read-only on-device pre-root gate (result in `docs/logs/gl_check.txt`); `jobs/altvos_install_050.py`: chunked 0.5.0 install/launch/verify.
- `tools/adb_shim.py`: adb CLI shim for `root.sh` (chunked push, small shell, tail -f, reboot).
- `docs/HANDOFF.md`: this file.
- `backup/`: read-only device snapshot (`packages*.txt`, `getprop.txt`, `settings_*.txt`, `meta.json`, `disabled_by_me.txt`).
- `restore.sh` / `restore.py`: re-enable `backup/disabled_by_me.txt` (or `--all-baseline`).
- `launch_job.sh`, `run_job.sh`, `run_repo_job.sh`: launchd job plumbing.
- `jobs/`: Python job scripts; `jobs/install_altvos.py` is the shared base module (`ensure()`, `run()`, `shot()`, `drop()`).
- `docs/logs/`: scrubbed curated run logs (`README.md` index): `debloat_batch1.txt`, `debloat_batch2.txt`, `root_run.txt` (root output), `gl_check.txt` (profile gate), `final_state.txt` (current verified state), `altvos_build.txt` (0.5.0 build), `restore_dryrun_44.txt`.
- `docs/screenshots/`: curated UI captures: `altvos_050_launcher.png` (Home), `ui_050_after_reboot.png` (After Reboot), `ui_050_scrolled.png` (Stained Glass: scrolled grid, frosted wallpaper + glass dock lens), `dns_shield_ui2.png` (DNS Shield Active).
- Raw run output (`logs/<label>.{out,err,rc}`, screenshots, probe dumps) is local-only and was removed after curation; jobs recreate it on the next run.
- `apps/dnsshield/` + `jobs/dns_install.py`: own DNS ad-blocker (`com.altvos.dnsshield` 1.0.0, `build/dns-shield.apk` md5 `d736c9b010c5c5efcadf25f7f578a0b0`).
- `tools/`: `build_altvos.sh`, `gradle-8.11.1/`, `ninja/`.
- `refs/`: `altvOS/` (patched source + `target/`), `dumbtv/`, root-lead repos.
- `fire-tv-cleanup/`: Fire TV rules docs + `launcher/` (gathin source; dirty working tree: `HomeRedirectService.java`, `res/xml/home_redirect_service.xml`, `app/build.gradle`).

## 8. Open questions

- `<modded-tv-apps-dir>` empty; modded TV app swap blocked until populated.
- Update-family: `com.amazon.device.software.ota`, `.override`, `com.amazon.firehomestarter` were disabled by `post_root.sh` (now in `disabled_by_me.txt`); OTA frozen. `com.amazon.device.rdmapplication` still untouched.
- Wi-Fi toggle test not directly runnable (`cmd wifi` no shell implementation; `svc wifi` prints `Killed`); always-on VPN re-provision verified via full reboot instead.
- `FireOSMetricsHelper.shouldLogInternalMetric` remains undecompiled (route c; not a lever, no need).
- Settings-grace code in `HomeRedirectService.onAccessibilityEvent` is inert under the root HOME setup unless gathin's a11y is re-enabled.
