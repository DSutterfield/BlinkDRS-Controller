from pathlib import Path
import difflib
p=Path('work/pi-opt-20261206-v4');out=[]
for name in ['portable_video.py','pc_helper_route_transfer.py','identity_candidates.py','animal_review_routes.py','route_frame_store.py','replay_frame_cache.py']:
 old=p/'originals'/name;new=p/'source'/name;before=old.read_bytes().decode()if old.exists()else''
 newline='\r\n'if'\r\n'in before else'\n';after=new.read_text().replace('\n',newline)
 out.extend(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile='a/'+name if old.exists()else'/dev/null',tofile='b/'+name))
(p/'candidate.patch').write_bytes(''.join(out).encode());print('Focused patch prepared:',len(out),'lines')
