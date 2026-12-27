"""Dry-run wrapper: show what restore.sh would re-enable, changing nothing."""
import os
import runpy
import sys

ROOT = os.environ.get('FIRE_TV_ROOT') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.argv = ['restore.py', '--ip', os.environ.get('FIRE_TV_IP', '192.168.1.50'), '--dry-run', '--state', os.environ.get('FIRE_TV_STATE', f'{ROOT}/backup/disabled_by_me.txt')]
runpy.run_path(os.path.join(ROOT, 'restore.py'), run_name='__main__')
