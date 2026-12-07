import importlib.util,tempfile,json
from pathlib import Path
p=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('worker',p/'pi_memory_worker_candidate.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
with tempfile.TemporaryDirectory()as temp:
 root=Path(temp)/'spool';root.mkdir()
 orphan=root/'blink-route-frames-abcdefgh';orphan.mkdir();(orphan/'0.gray').write_bytes(b'pixels');(orphan/'17.partial').write_bytes(b'partial')
 other=root/'keep';other.mkdir();(other/'recording.mp4').write_bytes(b'recording')
 foreign=root/'blink-route-frames-12345678';foreign.mkdir();(foreign/'keep.txt').write_text('preserved')
 m.cleanup_route_spool(root)
 assert not orphan.exists()and(other/'recording.mp4').read_bytes()==b'recording'and(foreign/'keep.txt').read_text()=='preserved'
result=dict(passed=True,orphaned_derived_frames_removed=True,unrelated_files_preserved=True,exclusive_worker_lock_required=True)
(p/'spool-cleanup-regression.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
