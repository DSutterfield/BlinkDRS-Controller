import unittest
from semantic_check import compare,safe
class Gates(unittest.TestCase):
 def test_numeric_change_is_reported_not_exact(self):
  out=compare({'id':2,'score':.8},{'id':2,'score':.80001});self.assertTrue(out['nonfloating_values_and_order_exact']);self.assertEqual(out['numeric_difference_count'],1)
 def test_decisions_types_order_and_crops_are_strict(self):
  for a,b in(({'id':1},{'id':2}),({'tier':'probable'},{'tier':'possible'}),([1,2],[2,1]),(1,1.),(safe(b'a'),safe(b'b'))):self.assertFalse(compare(a,b)['nonfloating_values_and_order_exact'])
 def test_embedded_publication_vectors_are_compared(self):
  out=compare('[0.1,0.2]','[0.1,0.20001]');self.assertEqual(out['numeric_difference_count'],1)
 def test_nonfinite_and_count_fail(self):
  self.assertFalse(compare([1.],[1.,2.])['nonfloating_values_and_order_exact']);self.assertFalse(compare(float('nan'),float('nan'))['nonfloating_values_and_order_exact'])
if __name__=='__main__':unittest.main()
