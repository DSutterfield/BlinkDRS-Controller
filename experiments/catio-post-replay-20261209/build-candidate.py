from pathlib import Path
P=Path('work/catio-post-replay-20261209');R=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller');C=P/'candidate'
for n in ['identity_candidates.py','identity_analysis.py','cat_review_evidence.py','pc_helper_bridge.py','release_info.py']:(C/n).write_bytes((R/n).read_bytes())
f=C/'identity_candidates.py';s=f.read_text(encoding='utf-8');s=s.replace('"""Household-specific candidate ranking. Cats remain possibilities, never confirmations."""','"""Household candidate ranking1.1.0,2026-12-09: scoped exact preparation."""');s=s.replace('def rank_candidates(', 'def _rank_candidates(',1);s=s.replace('from identity_analysis import normalized\n query=', 'from identity_analysis import normalized\n query=',1);s=s.replace("v=normalized(json.loads(row['embedding']))", "v=normalized_reference(conn,row['embedding'])");s=s.replace('if len(_CACHE)>=16:_CACHE.clear()', 'if len(_CACHE)>=16:_CACHE.clear();_drop_prepared_heads()');pos=s.index('\ndef _rank_candidates');s=s[:pos]+'\n'+(P/'scoring-internals.py').read_text(encoding='utf-8').split("\n''",1)[0]+s[pos:]
start=s.index(' names,xm,ym,coef,rows=head;values=');end=s.index('\ndef store_candidates',start);tail=s[start:end];wrapper='''
def rank_candidates(conn,kind,model,vector,exclude_clip=None,*,prepared_head=False):
 scope=_SCORE_SCOPE.get()
 if scope is None or not scope.accepts(conn)or type(exclude_clip)is not type(scope.catalog_id)or exclude_clip!=scope.catalog_id:
  return _rank_candidates(conn,kind,model,vector,exclude_clip,prepared_head=prepared_head)
 if kind not in ('Cat','Dog') or not model or not model.startswith('dinov2-small-cls-v1:') or vector is None or len(vector)!=384:return []
 import numpy as np
 from identity_analysis import normalized
 query=np.array(normalized(vector))
 try:key=(kind,model,exclude_clip);entry=scope.heads.get(key)
 except MemoryError:
  scope.pressure();return _rank_candidates(conn,kind,model,vector,exclude_clip,prepared_head=prepared_head)
 if entry is not None and(entry[0]is None or _CACHE.get(entry[0])is entry[1]):
  scope.stats['head_hits']+=1;head=entry[1]
 else:
  scope.heads.pop(key,None);scope.stats['head_misses']+=1
  head=_rank_candidates(conn,kind,model,vector,exclude_clip,prepared_head=True)
  cachekey=next((k for k,v in _CACHE.items()if v is head),None)
  try:
   if len(scope.heads)>=16:scope.heads.clear()
   scope.heads[key]=(cachekey,head)
  except MemoryError:scope.pressure()
 if not head:return []
 if prepared_head:return head
'''+tail
s=s[:end]+wrapper+s[end:];compile(s,str(f),'exec');f.write_text(s,encoding='utf-8',newline='')
f=C/'identity_analysis.py';s=f.read_text(encoding='utf-8');s='# Identity scoring1.2.139,2026-12-09: attempt-scoped gallery preparation.\n'+s;s=s.replace('    vector = normalized(vector)\n    scores = {}','    vector = normalized(vector)\n    from identity_candidates import normalized_reference\n    scores = {}',1);s=s.replace("sample = normalized(json.loads(row['embedding']))", "sample = normalized_reference(conn,row['embedding'])",1);s=s.replace('\ndef prepare_detections(', '\nfrom identity_candidates import scoped_scoring\n\n@scoped_scoring\ndef prepare_detections(',1);compile(s,str(f),'exec');f.write_text(s,encoding='utf-8',newline='')
f=C/'cat_review_evidence.py';s=f.read_text(encoding='utf-8');s=s.replace('"""Read-only feature/rank aggregation for review hints, with separated views."""','"""Review aggregation1.1.0,2026-12-09: reuse exact reference normalization."""').replace('from identity_candidates import rank_candidates','from identity_candidates import rank_candidates, normalized_reference');s=s.replace("u=normalized(json.loads(r['embedding']))", "u=normalized_reference(conn,r['embedding'])").replace('u=normalized(json.loads(r[0]))','u=normalized_reference(conn,r[0])');compile(s,str(f),'exec');f.write_text(s,encoding='utf-8',newline='')
f=C/'pc_helper_bridge.py';s=f.read_text(encoding='utf-8').replace('Controller bridge 1.2.138, 2026-12-09','Controller bridge 1.2.139, 2026-12-09');needle="    os.environ['BLINK_ROUTE_VALIDATION_CACHE_MB']=str(cache_mb)";s=s.replace(needle,needle+"\n    prepared_scoring=config.get('prepared_identity_scoring',False) if live else False\n    if type(prepared_scoring)is not bool:raise ValueError('Invalid server prepared scoring setting')\n    os.environ['BLINK_PREPARED_IDENTITY_SCORING']='1'if prepared_scoring else'0'",1);f.write_text(s,encoding='utf-8',newline='')
(C/'release_info.py').write_text('VERSION = "1.2.139"\nUPDATED = "2026-12-09"\n',encoding='utf-8',newline='')
print('Five candidate modules staged; production unchanged')
