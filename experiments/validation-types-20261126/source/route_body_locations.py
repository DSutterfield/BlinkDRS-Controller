"""Resolve broad animal crops into independently supported original body boxes."""
import math


def replace_mixed(kept, candidates):
 from cat_vector_tracker import coverage,center,diagonal
 from identity_worker import overlap
 import numpy as np
 output=[];replacements=[]
 for original in kept:
  box=original['box'];area=(box[2]-box[0])*(box[3]-box[1])
  if original['subject_type']not in('Cat','Dog')or area<=0 or original.get('confirmed')or original.get('identity_id')is not None or original.get('analysis_excluded'):
   output.append(original);continue
  bodies=[]
  for d in sorted(candidates,key=lambda d:d['confidence'],reverse=True):
   b=d['box'];body_area=(b[2]-b[0])*(b[3]-b[1])
   if d['subject_type']!=original['subject_type']or d['confidence']<.3 or not d.get('body_type_confirmed'):continue
   if coverage(box,b)<.75 or not 0<body_area<.85*area:continue
   if any(overlap(b,p['box'])>.15 or max(coverage(b,p['box']),coverage(p['box'],b))>.3 or np.linalg.norm(center(b)-center(p['box']))<.35*max(diagonal(b),diagonal(p['box']))for p in bodies):continue
   bodies.append(d)
  if len(bodies)>=2:
   output.extend(bodies);replacements.append(dict(box=box,bodies=[d['box']for d in bodies]))
  else:output.append(original)
 unique=[]
 for d in output:
  if not any(d['subject_type']==p['subject_type']and (overlap(d['box'],p['box'])>.65 or max(coverage(d['box'],p['box']),coverage(p['box'],d['box']))>.9)for p in unique):unique.append(d)
 return unique,replacements
