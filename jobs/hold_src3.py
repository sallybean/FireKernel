"""Find which binary on device contains the 'Activity start request from' string, then pull it."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base

LOCAL = os.environ.get('FIRE_TV_FW_DIR', '/tmp/firetv-fw')
MSG = 'Activity start request from'


def rlong(cmd, secs=180.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out


def main():
    os.makedirs(LOCAL, exist_ok=True)
    print('== raw grep in framework/arm + oat', flush=True)
    print(rlong(f"grep -l '{MSG}' /system/framework/arm/* /system/framework/oat/arm/* 2>/dev/null | head -20", 180.0).strip(), flush=True)
    print('== raw grep in priv-app/app apks', flush=True)
    print(rlong(f"grep -l '{MSG}' /system/priv-app/*/*.apk /system/app/*/*.apk 2>/dev/null | head -20", 240.0).strip(), flush=True)
    print('== raw grep in /system/lib', flush=True)
    print(rlong(f"grep -l '{MSG}' /system/lib/*.so 2>/dev/null | head -20", 120.0).strip(), flush=True)
    print('== raw grep in /data/system (dexoat/oat)', flush=True)
    print(rlong(f"ls -d /data/app/*/oat/arm /data/dalvik-cache/arm 2>/dev/null; grep -l '{MSG}' /data/dalvik-cache/arm/* 2>/dev/null | head -10", 180.0).strip(), flush=True)
    base.drop()


if __name__ == '__main__':
    main()
