"""Read-only: full stack of com.gathin.tvhome crash + crash counts."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base

def rlong(cmd, secs=60.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    return out.decode('utf-8', 'replace') if isinstance(out, bytes) else out

def main():
    out = rlong("logcat -d -b crash -v time | grep -n 'com.gathin' | tail -5", 30.0)
    print('== gathin crash lines ==', flush=True)
    print(out.strip(), flush=True)
    print('== last gathin crash block ==', flush=True)
    out = rlong("logcat -d -b crash -v time | awk '/com.gathin.tvhome/{found=NR} {lines[NR]=$0} END{start=found-1; if(start<1) start=1; for(i=start;i<=NR;i++) print lines[i]}' | tail -60", 30.0)
    print(out.strip()[:5000], flush=True)
    print('== count of gathin FATALs in crash buffer ==', flush=True)
    print(rlong("logcat -d -b crash -v time | grep -c 'Process: com.gathin.tvhome'", 30.0).strip(), flush=True)
    print('== am I able to see app crash dialog? current focus ==', flush=True)
    print(rlong('dumpsys window | grep -E "mCurrentFocus" | head -1', 40.0).strip(), flush=True)
    print('== uptime ==', flush=True)
    print(rlong('uptime', 15.0).strip(), flush=True)
    base.drop()

if __name__ == '__main__':
    main()
