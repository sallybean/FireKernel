import os, socket, time, sys
ROOT = os.environ.get('FIRE_TV_ROOT') or os.path.dirname(os.path.abspath(__file__))
FIRE_TV_IP = os.environ.get('FIRE_TV_IP', '192.168.1.50')
out = []
for h, p in [('192.168.1.1', 53), ('192.168.1.60', 5555), (FIRE_TV_IP, 5555), ('1.1.1.1', 443)]:
    s = socket.socket(); s.settimeout(2.5)
    try:
        s.connect((h, p)); out.append(f"{h}:{p} OPEN")
    except OSError as e:
        out.append(f"{h}:{p} errno={e.errno} {e.strerror}")
    finally:
        s.close()
open(os.path.join(ROOT, 'netcheck.out'), 'w').write("\n".join(out) + "\n")
