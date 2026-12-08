import unittest
from unittest.mock import patch
from route_association_budget import AssociationBudget

class StageBudgets(unittest.TestCase):
 def setUp(self):
  self.now=0.;self.clock=patch('route_association_budget.time.monotonic',side_effect=lambda:self.now);self.clock.start();self.addCleanup(self.clock.stop)
 def budget(self,source=120,cancel=lambda:None):
  b=AssociationBudget(180,cancel,source_seconds=source);b.restart();return b
 def test_source_loading_is_separate_from_matching(self):
  b=self.budget();self.now=170
  b.source_load(lambda:setattr(self,'now',280));b();self.assertEqual(b.elapsed(),dict(association_seconds=170,source_seconds=110))
 def test_matching_still_times_out_after_source_load(self):
  b=self.budget();self.now=170;b.source_load(lambda:setattr(self,'now',280));self.now=291
  with self.assertRaisesRegex(TimeoutError,'route-association'):b()
 def test_cumulative_source_allowance_is_bounded(self):
  b=self.budget();b.source_load(lambda:setattr(self,'now',70))
  with self.assertRaisesRegex(TimeoutError,'source-picture'):b.source_load(lambda:setattr(self,'now',121))
  self.assertIsNone(b.source_started)
 def test_source_deadline_is_checked_during_read(self):
  b=self.budget()
  def read():self.now=121;b()
  with self.assertRaisesRegex(TimeoutError,'source-picture'):b.source_load(read)
  self.assertIsNone(b.source_started)
 def test_external_cancellation_remains_active_inside_read(self):
  stop=[False]
  def cancel():
   if stop[0]:raise RuntimeError('cancelled')
  b=self.budget(cancel=cancel)
  def read():stop[0]=True;b()
  with self.assertRaisesRegex(RuntimeError,'cancelled'):b.source_load(read)
  self.assertIsNone(b.source_started)
 def test_source_corruption_is_never_swallowed(self):
  b=self.budget()
  with self.assertRaisesRegex(ValueError,'altered pixels'):b.source_load(lambda:(_ for _ in()).throw(ValueError('altered pixels')))
  self.assertIsNone(b.source_started)
 def test_default_keeps_original_wall_budget(self):
  b=self.budget(source=0)
  def read():self.now=181;b()
  with self.assertRaisesRegex(TimeoutError,'route-association'):b.source_load(read)
 def test_initial_inventory_remains_outside_matching(self):
  b=self.budget();self.now=300;b.restart();b();self.assertEqual(b.elapsed()['association_seconds'],0)
 def test_cannot_refund_preexisting_compute_timeout(self):
  b=self.budget();self.now=181
  with self.assertRaisesRegex(TimeoutError,'route-association'):b.source_load(lambda:None)
 def test_invalid_and_unbounded_allowances_fail_closed(self):
  for args in ((True,120),(180,121),(float('inf'),0),(180,-1),(180,float('nan'))):
   with self.assertRaises(ValueError):AssociationBudget(args[0],lambda:None,source_seconds=args[1])
