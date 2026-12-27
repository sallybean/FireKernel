"""Locate the jar/apk that ships com.amazon.policy.keypolicymanager.FireTVKeyPolicyManager."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base

NEEDLE = 'FireTVKeyPolicyManager'
NEEDLE2 = 'com/amazon/policy/keypolicymanager'


def rlong(cmd, secs=240.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out


def main():
    print('== framework jars', flush=True)
    print(rlong(f"grep -la '{NEEDLE}' /system/framework/*.jar 2>/dev/null | head -20", 240.0).strip(), flush=True)
    print('== framework oat/arm', flush=True)
    print(rlong(f"grep -la '{NEEDLE}' /system/framework/oat/arm/* /system/framework/arm/* 2>/dev/null | head -20", 240.0).strip(), flush=True)
    print('== priv-app / app apks', flush=True)
    print(rlong(f"grep -la '{NEEDLE}' /system/priv-app/*/*.apk /system/app/*/*.apk 2>/dev/null | head -20", 300.0).strip(), flush=True)
    print('== system libs', flush=True)
    print(rlong(f"grep -la '{NEEDLE}' /system/lib/*.so /system/lib/hw/*.so /vendor/lib/*.so 2>/dev/null | head -20", 180.0).strip(), flush=True)
    print('== other dirs', flush=True)
    print(rlong(f"ls -la /system/fos* /system/amazon* /system/fireos* 2>/dev/null | head -40; grep -rla '{NEEDLE}' /system/etc /system/usr 2>/dev/null | head -10", 240.0).strip(), flush=True)
    print('== all framework files', flush=True)
    print(rlong("ls -la /system/framework/ | head -60", 30.0).strip(), flush=True)
    base.drop()


if __name__ == '__main__':
    main()
