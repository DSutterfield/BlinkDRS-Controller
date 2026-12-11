"""Adapt the proven idle-only paired-source transaction; never changes live files."""
from pathlib import Path
P=Path(__file__).resolve().parent;T=P.parent/'catio-post-replay-20261209'
for n in('deploy-pair.py','deploy-pi.py','dell-ready.py','capture-runtime.py'):
 s=(T/n).read_text().replace('catio-post-replay-20261209','pi-compact-references-20261210').replace('BlinkDRS Catio scoring 20261209','BlinkDRS compact reference rollout20261210')
 s=s.replace("('identity_candidates.py','identity_analysis.py','cat_review_evidence.py','pc_helper_bridge.py','release_info.py')","('pc_helper_snapshot.py','pc_helper_bridge.py','release_info.py')")
 s=s.replace("'1.2.139'","'1.2.140'").replace("'1.2.138'","'1.2.139'").replace("'2026-12-09'","'2026-12-10'")
 if n=='deploy-pair.py':
  s=s.replace("manifest['version']=='1.1.6'","manifest['version']=='1.1.8'").replace('backup-before-prepared-score-139-','backup-before-reference-export-140-')
  s=s.replace("atomic(R/'config.json',dict(cfg,enabled=False));until", "remote(P/'begin-deploy.sh');atomic(R/'config.json',dict(cfg,enabled=False));until")
  s=s.replace('Paired scoring code installed with scoring optimization OFF','Paired reference export source installed with bounded-copy optimization OFF')
 if n=='deploy-pi.py':
  s=s.replace("assert q['passed'] and q['all_three_outputs_exact']","assert q['passed'] and read(P/'result.json')['passed']")
  s=s.replace("cfg.get('prepared_identity_scoring',False)is False","cfg.get('prepared_identity_scoring',False)is True")
  s=s.replace("cfg['prepared_identity_scoring']=False;cfg['validation_cache_audit_directory']=''","cfg['bounded_reference_export']=False;cfg['validation_cache_audit_directory']=''")
  s=s.replace('prepared_scoring=False','prepared_scoring=True,bounded_reference_export=False')
 if n=='dell-ready.py':s=s.replace("c['proposal_ai_threads']==1","c['proposal_ai_threads']==2").replace('proposal_threads=1','proposal_threads=2')
 if n=='capture-runtime.py':s=s.replace("dell_monitor_version='1.1.2'","dell_monitor_version='1.1.3',dell_wrapper_version='1.1.8',dell_proposal_threads=2")
 (P/n).write_text(s)
(P/'begin-deploy.sh').write_text("set -eu\npython3 - <<'PY'\nfrom pathlib import Path\nP=Path('/home/dan/BlinkDVR/.deployment-checks/pi-compact-references-20261210')\nassert(P/'drain-state.json').exists()\n(P/'deploy-in-progress').write_text('Source-only paired transaction; claims paused until verification')\nPY\n",newline='\n')
print('Generated paired source deployment and native readiness checks')
