"""Immutable, revision-checked in-flight gallery reuse1.0.1,2026-12-13.

The native SQL pool/order is unchanged. Each consumer projects the original
binding to its own clip and rechecks that exact query set against the live DB.
"""
from pathlib import Path
import time,secrets,json
from verifier_inputs import export_gallery,file_sha,fresh,canonical
from verifier_wire import atomic,Rejected

def project(binding,cid):
 key=str(cid)
 if key not in binding['scope']:raise Rejected('Clip outside frozen gallery scope')
 out=json.loads(canonical(binding));out['scope']={key:out['scope'][key]}
 out['query_fingerprints']={k:v for k,v in out['query_fingerprints'].items()if ':'not in k or k.startswith(key+':')}
 return out

class GalleryCache:
 def __init__(self,db,root):self.db=Path(db);self.root=Path(root)
 def get(self,c,cid):
  self.root.mkdir(exist_ok=True);start=time.monotonic()
  entries=sorted(self.root.glob('*/gallery-private.json'),key=lambda p:p.stat().st_mtime,reverse=True)
  if len(entries)>8:raise Rejected('Retained gallery bound; use native fallback')
  for p in entries:
   v=json.loads(p.read_text());binding=v['binding']
   if str(cid)not in binding['scope']:continue
   selected=project(binding,cid)
   if fresh(c,selected):
    path=p.parent/'gallery.sqlite'
    if path.stat().st_size!=v['bytes']or file_sha(path)!=v['sha256']:raise Rejected('Cached gallery changed')
    return dict(v,binding=selected,path=str(path),reused=True,seconds=time.monotonic()-start)
   break # A newer stale generation must not trigger repeated scans of old copies.
  if len(entries)>=8:raise Rejected('Retained gallery bound; use native fallback')
  issued={json.loads(p.read_text())['binding']['catalog_id']for p in self.root.parent.glob('*/job.json')}
  candidates=[cid]
  candidates.extend(r[0]for r in c.execute("SELECT catalog_id FROM pc_helper_leases WHERE status='leased'ORDER BY rowid")if r[0]!=cid and r[0]not in issued)
  if len(candidates)<3:
   candidates.extend(r[0]for r in c.execute("SELECT catalog_id FROM identity_analysis_jobs WHERE state='queued'ORDER BY updated_at,catalog_id LIMIT 3")if r[0]not in candidates)
  folder=self.root/secrets.token_hex(16);folder.mkdir();path=folder/'gallery.sqlite'
  v=export_gallery(self.db,path,candidates[:3]);atomic(folder/'gallery-private.json',v)
  selected=project(v['binding'],cid)
  if not fresh(c,selected):raise Rejected('Gallery changed while exporting')
  return dict(v,binding=selected,path=str(path),reused=False,seconds=time.monotonic()-start)
