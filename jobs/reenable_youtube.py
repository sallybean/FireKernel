"""Re-enable com.amazon.firetv.youtube (operator: exclude YouTube from batch 2)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base

def rlong(cmd, secs=60.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    return out.decode('utf-8', 'replace') if isinstance(out, bytes) else out

def main():
    base.run('input keyevent KEYCODE_WAKEUP', 15.0)
    print('before:', 'com.amazon.firetv.youtube' in rlong('pm list packages -d').splitlines().__str__(), flush=True)
    print(rlong('pm enable --user 0 com.amazon.firetv.youtube', 30.0).strip(), flush=True)
    dis = {l[8:].strip() for l in rlong('pm list packages -d').splitlines() if l.startswith('package:')}
    ena = {l[8:].strip() for l in rlong('pm list packages -e').splitlines() if l.startswith('package:')}
    print('youtube disabled?', 'com.amazon.firetv.youtube' in dis, ' enabled?', 'com.amazon.firetv.youtube' in ena, flush=True)
    print('disabled_count=', len(dis), flush=True)
    print('focus:', rlong('dumpsys window | grep -E "mCurrentFocus" | head -1', 40.0).strip(), flush=True)
    base.drop()

if __name__ == '__main__':
    main()
