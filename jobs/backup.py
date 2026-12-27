import runpy, sys
sys.argv = ['backup.py', '192.168.1.50', '/path/to/firetv/backup']
runpy.run_path('/path/to/firetv/backup.py', run_name='__main__')
