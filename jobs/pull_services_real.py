import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base
LOCAL = os.environ.get('FIRE_TV_FW_DIR', '/tmp/firetv-fw')
def rlong(cmd, secs=180.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out
print(rlong('ls -la /system/framework/services.jar /system/framework/fosframework.jar /system/framework/framework.jar /system/framework/ext.jar /system/framework/oat/arm/services.odex', 30.0).strip(), flush=True)
print(rlong('md5sum /system/framework/services.jar /system/framework/fosframework.jar /system/framework/framework.jar /system/framework/oat/arm/services.odex', 30.0).strip(), flush=True)
for name in ['services.jar', 'fosframework.jar', 'framework.jar', 'oat/arm/services.odex']:
    dst = os.path.join(LOCAL, os.path.basename(name))
    try:
        base.ensure().pull('/system/framework/' + name, dst)
        print('pulled', name, os.path.getsize(dst), flush=True)
    except Exception as e:
        print('pull failed', name, type(e).__name__, e, flush=True)
base.drop()
