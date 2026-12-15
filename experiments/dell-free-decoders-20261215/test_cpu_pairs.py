import unittest,struct
from cpu_pairs import parse_cores,plan,expected

def record(mask,flags=0,group=0,efficiency=0):
 data=bytearray(48);struct.pack_into('<II',data,0,0,48);struct.pack_into('<BB',data,8,flags,efficiency);struct.pack_into('<H',data,30,1);struct.pack_into('<QH',data,32,mask,group);return bytes(data)

class CpuPairsTests(unittest.TestCase):
 def info(self,values=(1,2,4,8,16,32)):
  return dict(active_groups=1,cores=parse_cores(b''.join(record(v)for v in values)),process_mask=sum(values),system_mask=sum(values))
 def test_three_distinct_physical_pairs_cover_system(self):
  layout=plan(self.info());self.assertEqual(layout['pairs'],[3,12,48]);self.assertEqual(sum(layout['pairs']),63)
  self.assertTrue(all(not(a&b)for i,a in enumerate(layout['pairs'])for b in layout['pairs'][i+1:]))
 def test_masks_derived_from_topology_not_assumed_numbers(self):
  self.assertEqual(plan(self.info((1,4,16,64,256,1024)))['pairs'],[5,80,1280])
 def test_rejects_smt_heterogeneous_groups_and_missing_cores(self):
  for field,value in [('flags',1),('group',1),('efficiency_class',1)]:
   info=self.info();info['cores'][0][field]=value
   with self.assertRaises(ValueError):plan(info)
  for key,value in [('active_groups',2),('process_mask',3),('system_mask',127)]:
   info=self.info();info[key]=value
   with self.assertRaises(ValueError):plan(info)
  info=self.info();info['cores'].pop()
  with self.assertRaises(ValueError):plan(info)
 def test_bad_topology_bytes_rejected(self):
  for data in (b'',record(1)[:-1],record(0),record(1)+b'bad'):
   with self.assertRaises(ValueError):parse_cores(data)
 def test_only_candidate_pinned_and_every_slot_checked(self):
  layout=plan(self.info())
  for mode in ('baseline-before','torch2-control','baseline-after'):
   for slot in (1,2,3):self.assertEqual(expected(mode,slot,layout),63)
  self.assertEqual([expected('candidate',slot,layout)for slot in(1,2,3)],[3,12,48]);self.assertEqual([expected('pinned-control',slot,layout)for slot in(1,2,3)],[3,12,48])
  for slot in (0,4,True,'1'):
   with self.assertRaises(ValueError):expected('candidate',slot,layout)
