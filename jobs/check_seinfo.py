import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base
def rlong(cmd, secs=120.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out
print(rlong("dumpsys package com.gathin.tvhome | grep -iE 'seinfo|signatures|signing|flags=|pkgFlags|privateFlags' | head -20", 60.0))
print(rlong("dumpsys package com.altvos | grep -iE 'seinfo|signatures|signing|flags=|pkgFlags|privateFlags' | head -20", 60.0))
print(rlong("dumpsys package com.amazon.tv.launcher | grep -iE 'seinfo|signatures|signing|flags=|pkgFlags|privateFlags' | head -20", 60.0))
print(rlong("ls -la /sepolicy /sys/fs/selinux/policy 2>&1; getenforce", 30.0))
print(rlong("id; cat /proc/self/attr/current 2>&1", 30.0))
