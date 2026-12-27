"""Pull the framework jars that hold ActivityManager code and search their dex for the block message."""
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base

LOCAL = os.environ.get('FIRE_TV_FW_DIR', '/tmp/firetv-fw')
MSG = b'Activity start request from'


def rlong(cmd, secs=120.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out


def main():
    os.makedirs(LOCAL, exist_ok=True)
    print('== big jars', flush=True)
    print(rlong('ls -laS /system/framework/*.jar 2>&1 | head -25', 30.0).strip(), flush=True)
    print('== oat dirs', flush=True)
    print(rlong('ls -la /system/framework/oat 2>&1; ls -la /system/framework/oat/arm 2>&1 | head -20; ls -la /system/framework/arm 2>&1 | head -20', 30.0).strip(), flush=True)
    names = ['services.jar', 'framework.jar', 'fosframework.jar', 'ext.jar', 'android.policy.jar', 'FireTvSysappsLib.jar']
    for name in names:
        p = f'/system/framework/{name}'
        dst = os.path.join(LOCAL, name)
        try:
            base.ensure().pull(p, dst)
            print('pulled', p, os.path.getsize(dst), flush=True)
        except Exception as e:
            print('pull failed', p, type(e).__name__, e, flush=True)
            continue
        if zipfile.is_zipfile(dst):
            with zipfile.ZipFile(dst) as z:
                for n in z.namelist():
                    if n.endswith('.dex'):
                        data = z.read(n)
                        if MSG in data:
                            print(f'  {name}!{n} contains the message ({len(data)} bytes dex)', flush=True)
                            with open(os.path.join(LOCAL, name + '.' + n.replace('/', '_')), 'wb') as f:
                                f.write(data)
    base.drop()


if __name__ == '__main__':
    main()
