"""Pull the fosservices/fosinit odex (they hold FireTVKeyPolicyManager) for local decompilation."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base

LOCAL = os.environ.get('FIRE_TV_FW_DIR', '/tmp/firetv-fw')


def rlong(cmd, secs=180.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out


def main():
    os.makedirs(LOCAL, exist_ok=True)
    print(rlong('ls -la /system/framework/oat/arm/fosservices.odex /system/framework/oat/arm/fosinit.odex /system/framework/fosservices.jar /system/framework/fosinit.jar', 30.0).strip(), flush=True)
    for name in ['oat/arm/fosservices.odex', 'oat/arm/fosinit.odex', 'fosservices.jar', 'fosinit.jar']:
        dst = os.path.join(LOCAL, os.path.basename(name))
        try:
            base.ensure().pull('/system/framework/' + name, dst)
            print('pulled', name, os.path.getsize(dst), flush=True)
        except Exception as e:
            print('pull failed', name, type(e).__name__, e, flush=True)
    base.drop()


if __name__ == '__main__':
    main()
