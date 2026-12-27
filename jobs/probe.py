import os, runpy, sys
os.environ["TV_HOST"] = "192.168.1.50"
sys.argv = ["tv.py", "--probe"]
runpy.run_path("/path/to/firetv/fire-tv-cleanup/tools/tv.py", run_name="__main__")
