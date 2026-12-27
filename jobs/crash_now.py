"""Read-only: identify processes behind the recent FATAL EXCEPTIONs."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base

def rlong(cmd, secs=60.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    return out.decode('utf-8', 'replace') if isinstance(out, bytes) else out

def main():
    print('== crash buffer FATAL summary ==', flush=True)
    out = rlong("logcat -d -b crash -v time | grep -E 'FATAL EXCEPTION|Process: |Caused by|^.*E/AndroidRuntime.*(Process|Exception)' | tail -40", 40.0)
    print(out.strip()[:4000], flush=True)
    print('== main logcat around 11:5x/12:0x AndroidRuntime ==', flush=True)
    out = rlong("logcat -d -v time -t 4000 | grep -E 'AndroidRuntime' | grep -E 'FATAL|Process:|Caused by|Exception' | tail -30", 40.0)
    print(out.strip()[:4000], flush=True)
    base.drop()

if __name__ == '__main__':
    main()
