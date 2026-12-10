from pathlib import Path
import json,shutil,hashlib
P=Path(__file__).resolve().parent;R=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller');a=json.loads((P/'profile-analysis.json').read_text());assert a['passed']and a['packet_equality_all_cases']and not a['configuration_deployed']
E=R/'experiments/dell-prepi-20261210';E.mkdir(exist_ok=True)
names=('dell_prepi_profiler.py','benchmark_base.py','safe_lease.py','test_safe_lease.py','json_atomic.py','coordinator.py','guard.py','guard.service','pause.sh','heartbeat.sh','resume.sh','verify-resume.sh','Start-Dell-PrePi-Profile.cmd','Start-Dell-PrePi-Profile.ps1','pi_replay_check_attempt2.py','pi_observer_attempt2.py','pi_replay_check_cache8.py','pi_observer_cache8.py','start-pi-check-attempt2.sh','start-pi-check-cache8.sh','analyze-profile.py','report-profile.py','read-pi-comparison.py','collect-pi-comparison.sh','record-profile.py','transfer-summary.json','profile-analysis.json','RESULTS.txt')
for n in names+('package-hashes.json',):shutil.copyfile(P/n,E/n)
(E/'README.txt').write_text('Private full-clip pre-Pi profiler1.0.0, December10,2026.\nRead RESULTS.txt and profile-analysis.json. These are the successful third\nprivate-run sources, with bounded retrying metadata/expiry and native import\nchecks. The two earlier failed attempts remain private. This is not an\nunattended installer or live analysis worker. Frozen footage, catalogs,\nreference/manifest/packet bytes, corpus-receipt and recognition-settings are\nexternal private fixtures. Stage those only in the qualified private Dell\npackage; source/model/renderer/input hashes and all native guards must pass.\nNever copy production credentials or publish a benchmark packet.\nThe model/quality code was unchanged. Cache64was NOT deployed.\n',encoding='utf-8')
shutil.copyfile(P/'RESULTS.txt',R/'Notes/Dell-PrePi-Profile-2026-12-10.txt')
line='Dell pre-Pi/cache profiling: Notes/Dell-PrePi-Profile-2026-12-10.txt. Cache8MiB retained after exact-output paired comparisons; focused proposal profiling is separate.'
if line not in(R/'README.md').read_text(encoding='utf-8'):
 with(R/'README.md').open('a',encoding='utf-8',newline='')as f:f.write('\n'+line+'\n')
(E/'source-hashes.json').write_text(json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in sorted(E.iterdir())if p.is_file()and p.name!='source-hashes.json'},indent=2),encoding='utf-8')
print('Recorded private-profile source and sanitized results; no footage, catalogs, packets, manifests, galleries or credentials')
