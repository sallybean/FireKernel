"""Read-only: what connectivitycontroller/dcp actually declare; check device-side content."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base

def rlong(cmd, secs=60.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    return out.decode('utf-8', 'replace') if isinstance(out, bytes) else out

def main():
    for p in ['com.amazon.connectivitycontroller','com.amazon.dcp']:
        print(f'==== {p} services/receivers with actions ====', flush=True)
        out = rlong(f'dumpsys package {p}', 40.0)
        keep = False
        for line in out.splitlines():
            s = line.strip()
            if s.startswith('Service Resolver Table') or s.startswith('Receiver Resolver Table'):
                keep = True
            elif s.startswith('Provider Resolver Table') or s.startswith('Activity Resolver Table') or s.startswith('Permissions:'):
                keep = False
            if keep and ('Service' in s or 'Receiver' in s or 'Action:' in s or 'filter' in s):
                print(' ', s[:160], flush=True)
    print('== dumpsys connectivity quick ==', flush=True)
    print(rlong('dumpsys connectivity | head -40', 30.0).strip()[:1200], flush=True)
    base.drop()

if __name__ == '__main__':
    main()
