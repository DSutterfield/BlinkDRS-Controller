import unittest,os,sys,subprocess
from pathlib import Path
class WindowsPriority(unittest.TestCase):
 @unittest.skipUnless(os.name=='nt','Windows process handles')
 def test_real_process_pseudohandle_sets_below_normal(self):
  source=Path(__file__).resolve().parent/'candidate/source'
  code=f"import sys,ctypes as c;from ctypes import wintypes as w;sys.path.insert(0,{str(source)!r});from pc_helper_background import background_priority;background_priority();k=c.WinDLL('kernel32',use_last_error=True);k.GetCurrentProcess.restype=w.HANDLE;k.GetPriorityClass.argtypes=[w.HANDLE];k.GetPriorityClass.restype=w.DWORD;assert k.GetPriorityClass(k.GetCurrentProcess())==0x4000"
  for _ in range(3):subprocess.run([sys.executable,'-B','-c',code],check=True,capture_output=True)
