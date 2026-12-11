"""Produce four protected-role jobs from retained PRIVATE fixtures1.0.0."""
from pathlib import Path
import sys,os,json,shutil,time
P=Path(__file__).resolve().parent;sys.path[:0]=[str(P),'/home/dan/BlinkDRS-Controller']
ROOT=Path('/var/lib/blinkdrs-verifier');F=Path('/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210/fixture')
from verifier_wire import *
from verifier_inputs import file_sha
assert os.geteuid()==__import__('pwd').getpwnam('dan').pw_uid
gallery=decode((P/'gallery-manifest-private.json').read_bytes());runtime=decode((P/'runtime-pins.json').read_bytes());assert file_sha(P/'gallery.sqlite')==gallery['sha256']
assert os.path.ismount(ROOT/'inputs/blobs'),'Archive object cache must be mounted'
os.umask(0o027);jobs=[]
def blob(p):
 h=file_sha(p);target=ROOT/'inputs/blobs'/h
 if target.exists():assert file_sha(target)==h
 else:
  t=target.with_name(h+'.producer.partial');shutil.copyfile(p,t);os.chmod(t,0o640);os.replace(t,target)
 return dict(sha256=h,bytes=target.stat().st_size)
for cid in (43084,43087,43106,43111):
 C=F/str(cid);m=decode((C/'manifest.json').read_bytes());packet=decode((C/'pending-result.json').read_bytes());assert sha(canonical(m))==packet['manifest_sha256']
 files={k:blob(p)for k,p in dict(video=C/'video.mp4',references=C/'references.sqlite',gallery=P/'gallery.sqlite',packet=C/'pending-result.json',manifest=C/'manifest.json').items()}
 binding=dict(catalog_id=cid,packet_sha256=files['packet']['sha256'],manifest_sha256=files['manifest']['sha256'],gallery_binding_sha256=sha(canonical(gallery['binding'])),runtime=runtime,retrospective_reference_rebind=True)
 job=new_job(binding,files);atomic(ROOT/'inputs/jobs'/(job['job_id']+'.json'),job);jobs.append(dict(catalog_id=cid,job_id=job['job_id']))
(P/'issued-jobs-private.json').write_text(json.dumps(jobs,indent=2));print(json.dumps(dict(passed=True,jobs=len(jobs),shared_gallery_bytes=gallery['bytes'])))
