"""Read-only: whole crash buffer."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base

def rlong(cmd, secs=60.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    return out.decode('utf-8', 'replace') if isinstance(out, bytes) else out

def main():
    out = rlong("logcat -d -b crash -v time", 40.0)
    print(out.strip()[-6000:], flush=True)
    print('== main log gathin context ==', flush=True)
    out = rlong("logcat -d -v time | grep -E 'gathin|PhotoDream' | tail -40", 40.0)
    print(out.strip()[:5000], flush=True)
    base.drop()

if __name__ == '__main__':
    main()
