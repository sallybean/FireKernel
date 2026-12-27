"""Read-only probe: update-ish packages + perms/services of riskier batch-2 candidates."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base

def rlong(cmd, secs=60.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    return out.decode('utf-8', 'replace') if isinstance(out, bytes) else out

def main():
    pkgs = [l[8:].strip() for l in rlong('pm list packages').splitlines() if l.startswith('package:')]
    print('== update/ota/dcp-ish packages ==', flush=True)
    for p in sorted(pkgs):
        if any(k in p.lower() for k in ['ota','update','upgrade','dcp','connectivity','dfu','software','sync','install']):
            print(' ', p, flush=True)
    for p in ['com.amazon.connectivitycontroller','com.amazon.dcp','com.amazon.device.bluetoothdfu','com.amazon.tv.easyupgrade','com.amazon.device.software.ota']:
        if p not in pkgs: continue
        print(f'== {p} ==', flush=True)
        print(rlong(f'dumpsys package {p} | grep -E "grantedPermissions|android.permission|Service|Receiver|Activity" | head -30', 30.0).strip()[:1800], flush=True)
    print('== enabled accessibility & settings snapshot ==', flush=True)
    print(rlong("settings get secure enabled_accessibility_services; settings get secure accessibility_enabled", 20.0).strip(), flush=True)
    base.drop()

if __name__ == '__main__':
    main()
