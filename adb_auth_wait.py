import os, sys, time, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from auth_wait import attempt
ips = sys.argv[1:]
threads = [threading.Thread(target=attempt, args=(ip, 300.0), daemon=False) for ip in ips]
for t in threads: t.start()
for t in threads: t.join()
