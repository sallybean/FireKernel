import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base

def rlong(cmd, secs=120.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out

print(rlong("ls -la /system/framework/ | head -80", 60.0))
print(rlong("for f in /system/framework/*.jar /system/framework/oat/arm/*.odex /system/framework/*.odex; do if grep -q 'AmazonA11yAuthorizerCallback' \"$f\" 2>/dev/null; then echo HIT $f; fi; done", 120.0))
