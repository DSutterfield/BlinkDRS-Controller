import unittest
import numpy as np
from ridge_solver import coefficients
class RidgeEquivalence(unittest.TestCase):
 def test_predictions_match_dual_for_weighted_and_rank_deficient_galleries(self):
  rng=np.random.default_rng(391)
  for rows,features in((8,16),(64,16),(100,64),(450,384)):
   for duplicate in(False,True):
    x=rng.normal(size=(rows,features));y=np.eye(4)[rng.integers(0,4,rows)];w=rng.uniform(.01,3,rows)
    if duplicate:x[rows//2:]=x[:rows-rows//2]
    xm=np.average(x,axis=0,weights=w);ym=np.average(y,axis=0,weights=w);a=(x-xm)*np.sqrt(w[:,None]);b=(y-ym)*np.sqrt(w[:,None]);old=a.T@np.linalg.solve(a@a.T+np.eye(rows),b);new=coefficients(a,b)
    np.testing.assert_allclose(new,old,rtol=1e-10,atol=1e-11)
    q=rng.normal(size=(80,features));np.testing.assert_allclose((q-xm)@new+ym,(q-xm)@old+ym,rtol=1e-10,atol=1e-10)
 def test_bad_input_is_rejected(self):
  for a,b in((np.ones((3,2),np.float32),np.ones((3,1))), (np.ones((3,2)),np.ones((2,1))), (np.full((3,2),np.nan),np.ones((3,1)))):
   with self.assertRaises(ValueError):coefficients(a,b)
if __name__=='__main__':unittest.main()
