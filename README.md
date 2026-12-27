# FireKernel: Exploits + What "Root" Is
This is a plain-language writeup of the whole Fire TV (`mantis`, Fire TV Stick 4K 1st Gen, Fire OS 6.7.1.1 / `NS6711`) job: where the device ended up, every mechanism I used to get there, and how the root I walked away with should be classified. No device serials, LAN addresses, or account names in here. If you want the reproducible bundle, that's in `FireKernel.md`, and `docs/ROOT_ASSESSMENT.md` has the full phase-by-phase record.

---

## 1. What this project is

It's a reversible debloat, a custom home screen, and a DNS filter for one Fire TV Stick 4K (1st Gen, `AFTMM` / `mantis`, Fire OS 6.7.1.1, Android 7.1.2 / API 25, kernel `4.4.120+ armv7l`), shipped as a bundle:

1. Debloat, disabled only. 44 Amazon/system packages are disabled with `pm disable-user` / `pm disable` (`backup/disabled_by_me.txt`). Nothing gets uninstalled through this path; `restore.sh` re-enables the same list from the state file. YouTube (`com.amazon.firetv.youtube`) and casting packages are left enabled on purpose, and `com.amazon.tv.settings.v2` (Settings) is untouched.
2. altvOS 0.5.0 set as the actual HOME. Upstream `bd0e766` plus three local patches (`patches/altvos/`): Fire OS 6 / API 25 compatibility and glass tuning (`0001`), persistent glass dock on scroll plus a Settings entry (`0002`), and a Home Screen app editor that no longer hides its own rows behind a dead `HOME_SET` preference (`0003`, local commit `5196de2`). The patched APK (`altvOS-armeabi-v7a-0.5.0-debug.apk`, md5 `12da9b22c2150fbf81e7c50a17c8f613`) is what's installed as `com.altvos`.
3. DNS Shield (`com.altvos.dnsshield`). A tiny self-built Android `VpnService` app: it spins up a local TUN (DNS `10.111.222.2`), forwards UDP/53 to AdGuard DNS (`94.140.14.14` / `94.140.15.15`), has a `BootReceiver`, and is registered as the always-on VPN (`settings put secure always_on_vpn_app com.altvos.dnsshield`, `always_on_vpn_lockdown 0`). DNS only btw.
4. GhostLock 4.4 `mantis-NS6711.5908` (a temporary in-memory root), used only to set the package/component/HOME state Android 7.1 won't let the `shell` user change. Not persistent and doesn't touch firmware, bootloader, LK, TEE, boot or recovery.
5. The discovery record: framework decompilation notes, closed routes, failed attempts, and root lead triage, in `docs/` (`ROOT_ASSESSMENT.md`, `HANDOFF.md`, `docs/logs/`).

### Final on-device state (verified after a full reboot)

| Area | State |
| --- | --- |
| Disabled packages | 44 (`pm list packages -d`), all recorded in `backup/disabled_by_me.txt` |
| HOME | `com.altvos/.LauncherActivity`, `isDefault=true`; only other candidate is `com.amazon.tv.settings.v2/.system.FallbackHome` |
| Amazon launcher | `com.amazon.tv.launcher` package still enabled (it hosts `MainSettingsActivity`); its components `com.amazon.tv.launcher/.ui.HomeActivity_vNext` and `com.amazon.firecard.deviceagent.session.PreBootReceiver` are disabled |
| Old first-build launcher | `com.gathin.tvhome` uninstalled (it was the old HOME that popped up whenever altVOS exited); APK kept locally for reinstall only |
| OTA / home-starter | `com.amazon.device.software.ota`, `.override`, `com.amazon.firehomestarter` disabled |
| DNS Shield | `com.altvos.dnsshield` running as always-on VPN; `doubleclick.net` → `127.0.0.1`, `google.com` resolves |
| Root | not present after reboot (`su` gone, SELinux Enforcing); `/data/local/tmp/gl/` keeps the GhostLock artifacts so it can be re-run |
| Bootloader / verified boot | Locked, `ro.boot.verifiedbootstate=green`, `ro.boot.veritymode=eio`, unchanged |

---

## 2. Every exploit / primitive used, in order

"Exploit" here kinda sums up to "bugs that won't brick my firestick".  A lot of this job is just ordinary shell-API use that happens to be powerful, so those are listed too, marked as *not an exploit*.

### 2.1 ADB over TCP access (not an exploit)

- ADB debugging was already on over the LAN (port 5555). My ADB key (`~/.android/adbkey`) was accepted, which gives a `shell`-uid (`2000`) remote shell through the stock `adbd`.
- That's the starting point. It grants nothing past the `shell` user's Android permissions, and everything before root happens inside those permissions.

### 2.2 Package disabling (not an exploit)

- `pm disable-user --user 0 <pkg>` for batch 1 (28 packages) and the approved batch 2 (13 packages: Streaming Services, Voice Assistant, Update Services; YouTube excluded, really for no reason) are normal package-manager calls the `shell` user is allowed to make.
- `pm disable --user 0` as `uid 0` later added three more: `com.amazon.device.software.ota`, `com.amazon.device.software.ota.override`, `com.amazon.firehomestarter`.

### 2.3 Component-level disabling + preferred-home shortcut (needs root)

- Non-root routes I tried and closed (documented in `docs/HANDOFF.md` and `docs/ROOT_ASSESSMENT.md`):
  - Accessibility-based HOME filtering: the accessibility service can't bind because Amazon's authorizer rejects untrusted packages.
  - Preferred-home via `cmd package set-home-activity` alone: `ActivityManagerService.chooseBestActivity` applies a priority shortcut for the Amazon launcher (priority 950), so altvOS loses even when it's marked preferred.
  - `pm disable-user --user 0 com.amazon.tv.launcher/.ui.HomeActivity_vNext` from `shell`: `PackageManagerService.setEnabledSetting` carries a `SHELL_UID` guard that blocks component-level state changes from `shell`.
- What actually did the job, inside the root payload (`root/post_root.sh`, running as `uid 0`):
  - `pm disable --user 0 com.amazon.tv.launcher/.ui.HomeActivity_vNext` (the Amazon HOME activity)
  - `pm disable --user 0 com.amazon.firecard.deviceagent.session.PreBootReceiver`
  - `pm disable --user 0 com.amazon.firehomestarter` (package)
  - `cmd package set-home-activity --user 0 com.altvos/.LauncherActivity`
- The first three are state changes the `shell` user isn't allowed to make; the last one then succeeds and sticks because the higher-priority competitor is gone. All four are `/data` package-manager state and survive reboot with no root present.

### 2.4 GhostLock 4.4 `mantis-NS6711.5908`: the kernel exploit (the only memory-corruption exploit)

Source: `refs/ghostlock44` (upstream commit `c54a068`), profile `mantis-NS6711.5908`, `verification = derived-untested`, profile gate `--check-profile` rc 0 on the device, host dry-run via `tools/adb_fake.py` rc 0. Binary `ghostlock_root`, md5 `f0b898b1a3d3f059adf3507c9de6f734`. Upstream is a temporary-root toolkit adapted from CVE-2026-43499 ("IonStack"); the GhostLock README credits CyberMeowfia (original IonStack exploit), IonStackQuest3 (ARM32 `setsockopt` stack-stamping reference) and gitchw/ghostlock-cve-2026-43499 (ARM32 futex-PI UAF reference).

Exploit path: `configfs-mm-reclaim-v1`. Here's the mechanics in the order `gl_root.c` runs them (log: `docs/logs/root_run.txt`):

1. Futex priority-inheritance UAF (ARM32). Three threads (waiter / owner / consumer) are set up and `futex(FUTEX_CMP_REQUEUE_PI)` is issued (`[m] returned errno=35`, the expected EAGAIN artifact). The futex-PI wakeup path keeps a pointer to a `rt_mutex_waiter` that's freed while still reachable, which makes it a kernel use-after-free.
2. ARM32 stack stamping (`setsockopt`). A crafted `setsockopt` option layout leaves attacker-chosen words on the kernel stack so the freed waiter's fields and next pointer are predictable (`prepare_stack_stamp`, `stamp_stack`).
3. Page reclaim (cross-cache via socket buffers). The freed slab page goes back to the buddy allocator and gets reclaimed by a socket-receive buffer spray (`prepare_reclaimed_page`, worker threads pinned to cores 2 and 3). One reclaimed socket then holds an attacker-built fake `file_operations` table plus fake lock words; the exploit scans the spray for the marker (`find_fake_fops_word`) and finds the socket owning the page (`[write] reclaim socket=103`).
4. Function-pointer write → fake fops. The UAF write overwrites the ashmem file's `f_op` / `miscdevice` fops pointer with the fake table address (`ASHMEM_MISC_FOPS` → reclaimed page). Opening `/dev/ashmem` now dispatches `read`/`write` through the fake table, whose entries are real kernel functions picked from the profile: `configfs_read_file` (`0xc01b8fd4`) and `configfs_write_file` (`0xc01b8e40`). The profile read slot gets validated at runtime (`read=c01b8fd4`) before it's used.
5. Arbitrary kernel read + constrained write. Through the fake ashmem fops the exploit gets `kernel_read_u32` / `kernel_read_once` (arbitrary kernel read) and a *fault-write* primitive (kernel zero/payload writes limited to selected addresses, used for credentials and the SELinux flags). It is not a general arbitrary-write API.
6. Credential patch. `find_current_task` walks the kernel task list from `init_task` to find `ghostlock_root`'s own `task_struct`; `patch_current_credentials` reads `real_cred`/`cred`, zeros all UID/GID fields and `securebits` (verified by reading the nine IDs back as zero), then grants full capabilities (`cap_effective=0000003fffffffff`). Result: `[root] uid=0 euid=0 gid=0`.
7. SELinux set permissive (RAM only). `kernel_set_permissive` locates the `selinux_enforcing`/`selinux_status_page` addresses from the profile and fault-writes the status page (`[perm] enforcing 1->0; status updated`). That's kernel memory, so it reverts to Enforcing on reboot.
8. In-memory `su` + root daemon. `install_su` mounts the exploit binary as `/system/xbin/su` (bind mount, no `/system` write), the root server publishes an abstract Unix socket `@ghostlock_root` (`--su` / `--exec` clients, shell and command service), and `--exec post_root.sh` runs the payload as uid 0 with `post_root.sh`'s output captured in `logs/root_run.out`.
9. Attempt record. Attempt 1 caused a watchdog reboot (`ro.boot.bootreason=wdt`); attempt 2 landed. The reboot itself is harmless; I verified everything across a full reboot afterward.

### 2.5 DNS Shield / always-on VPN (not an exploit)

- `VpnService` + TUN: an ordinary user-app capability granted by Android when the user (or adb shell through `settings put secure`) turns the VPN on. `always_on_vpn_app` is a `secure` settings write that the `shell` user is allowed to make (`settings get global` returns null; the keys live in the `secure` namespace).
- The DNS forwarding logic is the app's own code; `BootReceiver` restarts it after boot.

### 2.6 altVOS patches (not an exploit)

- Code changes in the launcher app (API 25 compatibility, glass rendering, the Home Screen editor). None of them bypasses a security boundary; they just fix app behavior on Fire OS 6 and point the Settings row at `com.amazon.tv.launcher/.ui.MainSettingsActivity`.

### 2.7 What I deliberately did NOT use

- No bootloader unlock (kamakiri bootrom short), no preloader/LK/TEE/boot/recovery writes, no downgrade, no firmware flashing, no `system` partition remount, no Magisk/ramdisk/init modification, no custom ROM.
- Bootloader stays locked, verified boot stays green, dm-verity stays `eio`.

---

## 3. How this root is classified

I'd call it a temporary in-memory root ("temp-root" / "soft root") obtained through a local kernel privilege-escalation exploit (CVE-2026-43499 "IonStack", GhostLock 4.4 `mantis` profile, exploit path `configfs-mm-reclaim-v1`).

What that means in practice:

| Property | This root |
| --- | --- |
| Type | Kernel-mode LPE (UAF → page reclaim → fake `file_operations` → cred patch). Not a bootloader/unlock root, not a system-partition root, not Magisk-style systemless root. |
| Scope | A single process (`ghostlock_root`) gets `uid=0` + full caps; it exposes `su`/`--exec` through an abstract socket daemon and a bind-mounted `/system/xbin/su`. SELinux is permissive only in RAM while the session lasts. |
| Persistence | None of the root itself. A reboot removes the daemon, the mount, the socket, the credential patch and the SELinux override; SELinux returns to Enforcing and `su` is gone. Only the package/component/preferred-home/VPN state written to `/data` persists (and that state is fully reversible: `restore.sh` + `cmd package set-home-activity`). |
| Reversibility of side effects | `/system` untouched (bind mount only), no firmware partitions written, `/data` changes are package-manager settings plus `/data/local/tmp/gl/` artifacts. |
| Root of trust | Unchanged. Bootloader locked, `verifiedbootstate=green`, `veritymode=eio`; the exploit lives entirely above the boot chain. |
| Risk profile | Same class as "a known kernel LPE CVE runs from an ADB shell": kernel memory corruption (attempt 1 already caused a watchdog reboot), no persistent backdoor, no boot-chain tamper. Re-running it after a reboot requires re-pushing/running `/data/local/tmp/gl/ghostlock_root` from a shell that ADB trusts. |
| Stable path (not attempted) | Bootrom unlock (kamakiri) → TWRP → persistent root / custom ROM. That is the only path that changes the trust state; it was declined and is out of scope for this job. |

### In short

> A debloated Fire OS 6.7.1.1 stick running altvOS as its persistent home screen and a small self-built always-on DNS filter. The only exploit used is GhostLock 4.4 (CVE-2026-43499, `configfs-mm-reclaim-v1`), which got me a temporary in-memory uid-0 long enough to disable the Amazon home components and pin altvOS. The bootloader's still locked, nothing was flashed, and after a reboot there's no root on the device, just the debloat stuff as before.


<ul>
  <li><a href="https://github.com/R0rt1z2/GhostLock">R0rt1z2/GhostLock</a>, pin <code>c54a068</code>; profile <code>mantis-NS6711.5908</code></li>
  <li><a href="https://github.com/NebuSec/CyberMeowfia">NebuSec/CyberMeowfia</a>, original IonStack (CVE-2026-43499) exploit</li>
  <li><a href="https://github.com/F-19-F/IonStackQuest3">F-19-F/IonStackQuest3</a>, ARM32 <code>setsockopt</code> stack-stamping reference</li>
  <li><a href="https://github.com/gitchw/ghostlock-cve-2026-43499">gitchw/ghostlock-cve-2026-43499</a>, ARM32 futex-PI UAF reference</li>
  <li><a href="https://www.cve.org/CVERecord?id=CVE-2026-43499">CVE-2026-43499</a></li>
  <li><a href="https://github.com/glukhsergey/altvOS">glukhsergey/altvOS</a>, pin <code>bd0e766</code></li>
  <li><a href="https://github.com/sallybean/FireKernel">sallybean/FireKernel</a> — not a source, just an honorable mention</li>
</ul>

<ul>
  <li><a href="https://github.com/itsmeterrylin/fire-tv-cleanup">itsmeterrylin/fire-tv-cleanup</a>, debloat rules + gathin launcher experiment</li>
  <li><a href="https://github.com/Gathin23/tv-vibehack">Gathin23/tv-vibehack</a>, upstream of fire-tv-cleanup</li>
  <li><a href="https://github.com/humblemuzzu/dumbtv">humblemuzzu/dumbtv</a>, pin <code>c14a518</code>, debloat list reconciliation</li>
  <li><a href="https://github.com/saisarathbb/firetv-clean-root">saisarathbb/firetv-clean-root</a>, pin <code>c6b01c0</code>, root research</li>
  <li><a href="https://github.com/seb5594/GhostLock-sheldon">seb5594/GhostLock-sheldon</a>, pin <code>32cec53</code>, root research</li>
  <li><a href="https://github.com/r0rt1z2/ghostlock">r0rt1z2/ghostlock</a>, pin <code>8ebd909</code>, root research</li>
  <li><a href="https://github.com/lzhiyong/termux-ndk">lzhiyong/termux-ndk</a>, <code>refs/termux-ndk</code> toolchain checkout</li>
  <li><a href="https://adguard.com/en/welcome.html">AdGuard DNS</a> — the upstream resolver DNS Shield forwards queries to</li>
</ul>

I'd try an actual deep root, but I can solder and I'm not sure I'm particularly happy with the chance of my two firesticks being bricked :/
