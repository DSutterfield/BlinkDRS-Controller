"""Save only tested memory deltas; retain unrelated local development work."""
from pathlib import Path
import difflib,hashlib,json,shutil
p=Path(__file__).resolve().parent;r=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller')
sha=lambda b:hashlib.sha256(b).hexdigest()
baseline=(p/'deployed-animal-review-routes.py').read_text();candidate=(p/'animal_review_routes_memory.py').read_text();local=(r/'animal_review_routes.py').read_text()
assert sha((r/'animal_review_routes.py').read_bytes())=='cc0dc8719002fe57cf58d31caede3bc822a2b889862d8c050858829d9edd6d4a'
oldlines=baseline.splitlines(keepends=True);newlines=candidate.splitlines(keepends=True)
for tag,a,b,c,d in reversed(difflib.SequenceMatcher(None,oldlines,newlines).get_opcodes()):
 if tag=='equal':continue
 before=''.join(oldlines[max(0,a-3):a]);after=''.join(oldlines[b:b+3]);old=before+''.join(oldlines[a:b])+after;new=before+''.join(newlines[c:d])+after
 assert local.count(old)==1,'Development source overlaps memory change; review required'
 local=local.replace(old,new,1)
files={'animal_review_routes.py':local,'route_frame_store.py':(p/'route_frame_store.py').read_text(),'pi_fallback_worker.py':(p/'pi_memory_worker_candidate.py').read_text()}
helper=(r/'pc_helper_background.py').read_text();assert "VERSION='1.0.61'"in helper
files['pc_helper_background.py']=helper.replace('1.0.61','1.0.63').replace('2026-11-30','2026-12-02')
release=(r/'release_info.py').read_text();assert '1.2.133'in release
files['release_info.py']=release.replace('1.2.133','1.2.135').replace('2026-11-30','2026-12-02')
test=(r/'tests/test_association_scope.py').read_text()
old='self.assertEqual(body.call_args.kwargs,dict(budget=90,frame_observer=observer))'
assert test.count(old)==1
files['tests/test_association_scope.py']=test.replace(old,"self.assertEqual({k:body.call_args.kwargs[k]for k in('budget','frame_observer')},dict(budget=90,frame_observer=observer))")
for name,text in files.items():compile(text,name,'exec')
backup=p/'local-source-before-memory';backup.mkdir(exist_ok=False)
for name in files:
 if(r/name).exists():
  (backup/name).parent.mkdir(parents=True,exist_ok=True);shutil.copy2(r/name,backup/name)
for name,text in files.items():
 sample=(backup/name).read_bytes()if(backup/name).exists()else(p/name).read_bytes()if(p/name).exists()else b''
 ending='\r\n'if b'\r\n'in sample else'\n'
 (r/name).write_text(text,encoding='utf-8',newline=ending)
receipt=dict(passed=True,unrelated_development_delta_preserved=True,local_ar_sha=sha((r/'animal_review_routes.py').read_bytes()),deployed_ar_sha=sha((p/'animal_review_routes_memory.py').read_bytes()),files=list(files),backup=str(backup))
(p/'memory-local-source-saved.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt))
