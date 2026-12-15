from pathlib import Path
import json,struct,unittest
from unittest.mock import patch,MagicMock
from decoder_affinity import decoder_mask,start,ReaderSubprocess
class DecoderPolicyTests(unittest.TestCase):
 def test_only_pinned_control_decoder_stays_pinned(self):
  layout={'full_mask':63,'pairs':[3,12,48]}
  for mode in ('baseline-before','torch2-control','candidate','baseline-after'):
   self.assertEqual([decoder_mask(mode,s,layout)for s in(1,2,3)],[63]*3)
  self.assertEqual([decoder_mask('pinned-control',s,layout)for s in(1,2,3)],[3,12,48])
 def test_invalid_slot_rejected(self):
  for slot in(0,4,True,'1'):
   with self.assertRaises(ValueError):decoder_mask('candidate',slot,{'full_mask':63,'pairs':[3,12,48]})
 def test_module_view_does_not_replace_global_popen(self):
  import subprocess
  original=subprocess.Popen;view=ReaderSubprocess('ffmpeg.exe',63,[]);self.assertIs(subprocess.Popen,original)
  with self.assertRaises(ValueError):view.Popen(['other.exe'])
 def test_failed_affinity_terminates_only_new_child(self):
  child=MagicMock();child.pid=123;child._handle=456;child.poll.return_value=None
  k=MagicMock();k.GetProcessId.return_value=123;k.SetProcessAffinityMask.return_value=0
  with patch('decoder_affinity.masks',return_value={'process_mask':3,'system_mask':63}),patch('decoder_affinity.subprocess.Popen',return_value=child)as create,patch('decoder_affinity.kernel',return_value=k):
   with self.assertRaises(OSError):start(['private-test.exe'],63)
  child.terminate.assert_called_once();child.wait.assert_called_once();self.assertTrue(create.call_args.kwargs['creationflags']&4)
