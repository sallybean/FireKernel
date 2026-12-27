"""Locate the framework code that prints 'Activity start request from ... stopped' and pull it for analysis."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base

LOCAL = os.environ.get('FIRE_TV_FW_DIR', '/tmp/firetv-fw')
MSG = 'Activity start request from'


def rlong(cmd, secs=120.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out


def main():
    os.makedirs(LOCAL, exist_ok=True)
    print('== framework jars', flush=True)
    print(rlong('ls -la /system/framework/*.jar 2>&1 | head -40', 30.0).strip(), flush=True)
    print('== grep for message', flush=True)
    print(rlong(f"grep -l '{MSG}' /system/framework/*.jar /system/framework/oat/arm/* 2>&1 | head -20", 120.0).strip(), flush=True)
    print('== settings mentioning home/launch/start', flush=True)
    print(rlong("settings list secure | grep -iE 'home|launch|start|policy|kso|amazon' | head -40", 30.0).strip(), flush=True)
    print(rlong("settings list global | grep -iE 'home|launch|start|policy|kso|amazon|background' | head -40", 30.0).strip(), flush=True)
    print('== pull matching jars', flush=True)
    out = rlong(f"grep -l '{MSG}' /system/framework/*.jar 2>/dev/null", 120.0).strip()
    for line in out.splitlines():
        p = line.strip()
        if not p.startswith('/system/framework/'):
            continue
        name = os.path.basename(p)
        dst = os.path.join(LOCAL, name)
        try:
            base.ensure().pull(p, dst)
            print('pulled', p, '->', dst, os.path.getsize(dst), flush=True)
        except Exception as e:
            print('pull failed', p, type(e).__name__, e, flush=True)
    base.drop()


if __name__ == '__main__':
    main()
