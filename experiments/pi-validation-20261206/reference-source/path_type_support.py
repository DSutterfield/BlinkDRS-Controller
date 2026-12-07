"""Type evidence for existing, uniquely located animal paths; no ID or joining."""
from cat_presence_policy import geometry,protected
from detector_species import reference_conflict

def supported_type(candidate,data,ranks):
 kind=candidate.get('resolved_type')
 if kind in('Cat','Dog'):return kind,'verified_reference_view'
 kind=candidate['subject_type']
 if kind not in('Cat','Dog')or candidate['confidence']<.3 or candidate.get('quality_score',0)<.2 or len(ranks)!=3:return None
 by={r['subject_type']:r for r in ranks};top=ranks[0];support=top['independent_similarities']
 if (top['subject_type']!=kind or top['score']<.5 or top['score']-by['Person']['score']<.3
     or len(support)<2 or support[1]<.5 or reference_conflict(kind,ranks,candidate['quality_score'])):return None
 from cat_proposals import MODEL_SHA256
 at=round(candidate['crop_seconds']*data['fps']);matched=[]
 for p in data['proposals']:
  if p['frame']!=at or p['confidence']<.3:continue
  d,cover,ratio=geometry(p['box'],candidate['box']);mutual=cover*min(ratio,1/ratio)
  if mutual<.5:continue
  if p['subject_type']!=kind:
   if p['confidence']>=.6:return None
   continue
  family=('yolo'if p.get('detector_model')=='yolo11s-cat-onnx-v1:'+MODEL_SHA256 else
          'ssd'if p.get('detector_model','').startswith('ssdlite-coco:')else None)
  if family:matched.append(family)
 if matched:return kind,'independent_detail_and_proposal'
 return None

def resolve(groups,candidates,data,rank):
 """A useful source crop may type one existing path, never choose between two."""
 proposed={id(g):set()for g in groups};audit=[]
 for c in candidates:
  if c.get('quality_score',0)<.2:continue
  answer=supported_type(c,data,rank(c))
  if answer is None:continue
  kind,method=answer;owners=[]
  for g in groups:
   for t in g:
    if abs(t.get('crop_seconds',t['first_seen_seconds'])-c['crop_seconds'])>1:continue
    d,cover,ratio=geometry(c['box'],t['review_crop_box']);mutual=cover*min(ratio,1/ratio)
    if d<=.6 and mutual>=(.5 if method=='independent_detail_and_proposal'else .25):owners.append(g);break
  if len(owners)!=1:continue
  owner=owners[0]
  if any(t['subject_type']!='Unknown'or protected(t)for t in owner):continue
  proposed[id(owner)].add(kind);audit.append(dict(source=c['key'],members=[t['key']for t in owner],kind=kind,method=method))
 for g in groups:
  kinds=proposed[id(g)]
  if len(kinds)==1:
   for t in g:t['subject_type']=next(iter(kinds))
 return audit

def screen_unsupported(tracks,candidates,data,rank):
 """Reject only unprotected weak singleton proposals with no animal support.

 All usable crops must be outside confirmed animal similarity support and favor
 a nonanimal Type. Any repeated location, other detector, useful animal glimpse,
 established path, or missing features keeps the card for review.
 """
 kept=[];rejected=[]
 for t in tracks:
  if (protected(t)or t.get('_review_link_keys')or t['subject_type']!='Unknown'or t.get('confidence',1)>=.75
      or t['first_seen_seconds']!=t['last_seen_seconds']or not t.get('embedding')):kept.append(t);continue
  views=[t]+t.get('views',[]);unsupported=True
  for v in views:
   r=rank(v)
   if (v.get('quality_score',0)<.2 or len(r)!=3 or r[0]['subject_type']!='Person'or r[0]['score']<.45
       or any(max(a['independent_similarities'],default=1)>=.45 for a in r)):
    unsupported=False;break
  if not unsupported:kept.append(t);continue
  box=t['review_crop_box'];at=round(t.get('crop_seconds',t['first_seen_seconds'])*data['fps'])
  corroborated=any(c['subject_type']in('Cat','Dog')and c['confidence']>=.3 and geometry(c['box'],box)[1]>=.4 for c in candidates)
  for p in data['proposals']:
   if p['confidence']<.3 or geometry(p['box'],box)[1]<.4:continue
   if p['frame']!=at or not p.get('detector_model','').startswith('ssdlite-coco:'):corroborated=True;break
  if corroborated:kept.append(t)
  else:rejected.append(t['key'])
 return kept,rejected
