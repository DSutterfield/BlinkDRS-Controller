import unittest,itertools
import numpy as np
from cat_vector_tracker import cost,assignments

def original(paths,detections,seconds,allow_parts=False,max_gap=1.):
    proposals=[]
    options=[[None]+[j for j,d in enumerate(detections)if cost(p,d,seconds,allow_parts,max_gap)is not None]for p in paths]
    for order in itertools.product(*options):
        used=[j for j in order if j is not None]
        if len(set(used))!=len(used):continue
        value=sum(.8 if j is None else cost(p,detections[j],seconds,allow_parts,max_gap)for p,j in zip(paths,order))
        proposals.append((value,order))
    proposals.sort(key=lambda p:p[0]);return proposals

class AssignmentCostCacheTests(unittest.TestCase):
    def test_every_joint_hypothesis_cost_and_tie_order_is_unchanged(self):
        rng=np.random.default_rng(42)
        for _ in range(15):
            paths=[dict(box=[x,y,x+100,y+100],seen=0,velocity=rng.uniform(-20,20,2),samples=2)for x,y in rng.uniform(0,60,(4,2))]
            detections=[dict(box=[x,y,x+100,y+100])for x,y in rng.uniform(0,80,(5,2))]
            for parts,gap,seconds in ((False,1.,.1),(True,2.25,.6)):
                self.assertEqual(assignments(paths,detections,seconds,parts,gap),original(paths,detections,seconds,parts,gap))
