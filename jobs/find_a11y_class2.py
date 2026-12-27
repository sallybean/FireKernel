import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base

def rlong(cmd, secs=120.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out

print(rlong("ls -la /system/framework/oat/arm/ /system/framework/arm/ 2>&1 | head -60", 60.0))
print(rlong("for f in /system/framework/oat/arm/*.odex /system/framework/oat/arm/*.vdex /system/framework/arm/*.odex /system/framework/arm/*.art /system/framework/arm/*.vdex; do [ -f \"$f\" ] || continue; c=$(grep -ac 'AmazonA11yAuthorizerCallback' \"$f\" 2>/dev/null); echo \"$c $f\"; done", 120.0))
print(rlong("md5sum /system/framework/oat/arm/fosservices.odex /system/framework/fosservices.odex 2>&1", 60.0))
