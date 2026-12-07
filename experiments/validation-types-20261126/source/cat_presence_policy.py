"""Offline-only cat presence/background experiment 0.1.0, 2026-11-26.
No clip numbers, expected names, target coordinates or learning in the policy.
"""
import math,hashlib
import numpy as np
def geometry(a,b):
 area=lambda r:max(0,r[2]-r[0])*max(0,r[3]-r[1])
 da=math.hypot(a[2]-a[0],a[3]-a[1]);db=math.hypot(b[2]-b[0],b[3]-b[1]);d=math.hypot((a[0]+a[2]-b[0]-b[2])/2,(a[1]+a[3]-b[1]-b[3])/2)/max(da,db,1)
 inter=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]));coverage=inter/max(1,min(area(a),area(b)));ratio=area(b)/max(1,area(a));return d,coverage,ratio
def edge(left,right,fps):
 dt=(right['frame']-left['frame'])/fps
 if not 0<dt<=3:return None
 d,cover,ratio=geometry(left['box'],right['box'])
 if not .1<=ratio<=10:return None
 stationary=cover>=.7 and d<=.35
 if not stationary and (dt>2 or d>.6+.2*dt):return None
 return d+.15*abs(math.log(ratio))+.08*dt
def route(seed,nodes,target,fps):
 n=[seed]+[v for v in nodes if seed['frame']<v['frame']<=target['frame']];n.sort(key=lambda v:v['frame']);cost=[float('inf')]*len(n);cost[0]=0.;prev=[None]*len(n)
 for j in range(1,len(n)):
  for i in range(j):
   if not math.isfinite(cost[i]):continue
   e=edge(n[i],n[j],fps)
   if e is not None and cost[i]+e<cost[j]:cost[j]=cost[i]+e;prev[j]=i
 targets=[i for i,v in enumerate(n)if v is target]
 if not targets or not math.isfinite(cost[targets[0]]):return None
 j=targets[0];chain=[]
 while j is not None:chain.append({k:n[j][k]for k in ('frame','box')});j=prev[j]
 return dict(cost=cost[targets[0]],chain=chain[::-1])

def reachable(seed,nodes,last_frame,fps):
 """Same existence test as route, shared across all targets of one seed.
 No identities, new edges, thresholds, or approximate pruning are introduced.
 """
 n=[seed]+sorted((v for v in nodes if seed['frame']<v['frame']<=last_frame),key=lambda v:v['frame']);seen=[True]+[False]*(len(n)-1)
 for j in range(1,len(n)):
  for i in range(j-1,-1,-1):
   if (n[j]['frame']-n[i]['frame'])/fps>3:break
   if seen[i]and edge(n[i],n[j],fps)is not None:seen[j]=True;break
 return {id(v)for v,yes in zip(n[1:],seen[1:])if yes}

def protected(t):
 return bool(t.get('confirmed')or t.get('analysis_excluded')or t.get('identity_id')is not None)

def recover_stationary(tracks,candidates,structure):
 # Existing conservative Cat/Dog type gate has already classified each view.
 usable=[c for c in candidates if c['confidence']>=.3 and c.get('resolved_type')in('Cat','Dog')and c.get('quality_score',0)>=.2]
 pairs=[]
 for i,a in enumerate(usable):
  matches=[]
  for b in usable[i+1:]:
   if a['resolved_type']!=b['resolved_type']or not .5<=b['seconds']-a['seconds']<=8:continue
   distance,coverage,ratio=geometry(a['box'],b['box'])
   if coverage>=.6 and distance<=.25 and .5<=ratio<=2:matches.append(b)
  # Simultaneous alternatives cannot be collapsed to one route.
  if len({b['seconds']for b in matches})!=len(matches):continue
  for b in matches:
   competitors=[q for q in usable if q is not a and q['seconds']==a['seconds']and q['resolved_type']==a['resolved_type']and geometry(q['box'],b['box'])[1]>=.6]
   if competitors:continue
   if min(structure(a)['p10'],structure(b)['p10'])>=.95:continue
   if any(geometry(c['box'],t.get('review_crop_box',t['box']))[1]>=.4 for c in(a,b)for t in tracks):continue
   pairs.append((a,b))
 selected=[];used=set()
 for a,b in pairs:
  if a['key']in used or b['key']in used:continue
  used.update((a['key'],b['key']));group=[]
  for c in(a,b):
   group.append(dict(key=c['key'],subject_type=c['resolved_type'],confidence=c['confidence'],first_seen_seconds=c['seconds'],last_seen_seconds=c['seconds'],crop_seconds=c['seconds'],box=c['box'],first_box=c['box'],review_crop_box=c['box'],crop_jpeg=c['crop_jpeg'],embedding=c['embedding'],embedding_model=c['embedding_model'],quality_score=c['quality_score'],detector_model='offline-detail-presence-v0.1.0',views=[]))
  selected.append(group)
 return selected

def screen_static(tracks,candidates,structure):
 kept=[];rejected=[]
 for t in tracks:
  if (protected(t)or t.get('_review_link_keys')or t.get('confidence',1)>=.75 or t['first_seen_seconds']!=t['last_seen_seconds']or t['subject_type']not in('Cat','Dog','Unknown')):
   kept.append(t);continue
  corroborated=any(c['confidence']>=.3 and c.get('resolved_type')in('Cat','Dog')and abs(c['seconds']-t.get('crop_seconds',t['first_seen_seconds']))>=.5 and geometry(c['box'],t['review_crop_box'])[1]>=.4 for c in candidates)
  stats=structure(dict(t,seconds=t.get('crop_seconds',t['first_seen_seconds']),box=t['review_crop_box']))
  if not corroborated and stats['samples']>=6 and stats['span']>=3 and stats['p10']>=.99:
   rejected.append(dict(key=t['key'],reason='unchanged structure, weak singleton, no independent animal support',**stats))
  else:kept.append(t)
 return kept,rejected

def certify(group,fingerprint):
 from animal_review_routes import Certificate,ISSUER,signature
 if not 2<=len(group)<=16 or any(protected(t)for t in group)or len({t['subject_type']for t in group})!=1:raise ValueError('Unsafe offline group')
 keys=sorted(t['key']for t in group);proof=Certificate(ISSUER,tuple(sorted(signature(t)for t in group)),fingerprint)
 for t in group:t.update(_animal_route_certificate=proof,_review_link_keys=keys)
 return keys
