from pathlib import Path
import shutil,json,hashlib
W=Path('work/dell-prepi-20261210');P=Path('work/dell-proposals-20261210');P.mkdir(exist_ok=True)
s=(W/'dell_prepi_profiler.py').read_text()
s=s.replace('prepi-20261210-attempt3','proposal-20261210-attempt1').replace('Dell pre-Pi profiling20261210','Dell proposal profiling20261210')
s=s.replace("os.environ['BLINK_PET_FEATURE_CACHE_MB']=str(spec['cache_mb'])","os.environ['BLINK_PET_FEATURE_CACHE_MB']='8';os.environ['BLINK_PROPOSAL_THREADS']=str(spec['proposal_threads'])")
s=s.replace('cache_mb','proposal_threads').replace('validation_frame_proposal_threads','validation_frame_cache_mb').replace('for proposal_threads in(8,64):','for proposal_threads in(1,2):').replace("('cache-'+str(proposal_threads))","('proposal-'+str(proposal_threads))").replace('if proposal_threads==8:','if proposal_threads==1:')
s=s.replace("corpus=PACKAGE/'corpus'","corpus=PACKAGE.parent/'Dell-PrePi-Profile-20261210/corpus'")
s=s.replace("('animal_review_routes',['recover'])","('animal_review_routes',['recover']),('animal_route_runtime',['run','collect','collect_native_bridge','collect_occlusion_bridge']),('route_oriented_locations',['collect'])")
s=s.replace("from cat_proposals import CatProposalDetector,MODEL_FILE","from cat_proposals import CatProposalDetector,MODEL_FILE\n  CatProposalDetector.detect=timed('proposal.detect',CatProposalDetector.detect)\n  from ort_proposals import CpuNet\n  CpuNet.forward=timed('proposal.forward',CpuNet.forward)")
needle="save(run/'ready.json',dict(pid=os.getpid()"
assert needle in s
s=s.replace(needle,"opts=models.cat_proposal_detector.net.session.get_session_options();assert opts.intra_op_num_threads==spec['proposal_threads']and opts.inter_op_num_threads==1;save(run/'ready.json',dict(pid=os.getpid()")
s=s.replace("state=dict(version='1.0.0',state='running',workers=3","state=dict(version='1.0.0',state='running',workers=3,pet_cache_mb=8")
s=s.replace('Strict recognition packet mismatch; do not deploy','Strict proposal-thread recognition packet mismatch; do not deploy')
assert 'for proposal_threads in(1,2):'in s and "('proposal-'+str(proposal_threads))"in s
(P/'dell_proposal_profiler.py').write_text(s,encoding='utf-8',newline='\n')
for n in('benchmark_base.py','json_atomic.py','safe_lease.py','test_safe_lease.py','recognition-settings.json','corpus-receipt.json'):shutil.copyfile(W/n,P/n)
for ext in('cmd','ps1'):
 s=(W/('Start-Dell-PrePi-Profile.'+ext)).read_text().replace('dell_prepi_profiler.py','dell_proposal_profiler.py').replace('Start-Dell-PrePi-Profile','Start-Dell-Proposal-Profile').replace('pre-Pi profiler','proposal-thread profiler')
 (P/('Start-Dell-Proposal-Profile.'+ext)).write_text(s,encoding='utf-8',newline='\r\n'if ext=='cmd'else'\n')
for n in('coordinator.py','guard.py','guard.service','pause.sh','heartbeat.sh','resume.sh','verify-resume.sh'):
 s=(W/n).read_text().replace('dell-prepi-20261210','dell-proposals-20261210').replace('Dell-PrePi-Profile-20261210','Dell-Proposal-Profile-20261210').replace('prepi-20261210-attempt3','proposal-20261210-attempt1').replace('Dell pre-Pi profiling20261210','Dell proposal profiling20261210').replace('blink-dell-prepi-guard-20261210','blink-dell-proposals-guard-20261210').replace('drain-started-attempt3.json','drain-started.json').replace('cache_mb','proposal_threads').replace('validation_frame_proposal_threads','validation_frame_cache_mb')
 (P/n).write_text(s,encoding='utf-8',newline='\n')
names=('dell_proposal_profiler.py','benchmark_base.py','json_atomic.py','safe_lease.py','test_safe_lease.py','recognition-settings.json','corpus-receipt.json','Start-Dell-Proposal-Profile.cmd','Start-Dell-Proposal-Profile.ps1')
(P/'package-hashes.json').write_text(json.dumps({n:hashlib.sha256((P/n).read_bytes()).hexdigest()for n in names},indent=2))
print('Prepared private proposal1/2 comparison; cache8, Torch/CV1, no production config changes')