from pathlib import Path
import shutil,json
P=Path(__file__).resolve().parent;R=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller');T=R/'experiments/deploy-lola-20261129';T.mkdir(parents=True,exist_ok=True)
assert json.loads((P/'pi-final/evidence/FINAL.json').read_text())['passed']
shutil.copy2(P/'RESULTS.md',R/'Notes/LolaDeployment-2026-11-29.md')
for d in ('evidence','pi-evidence'):(T/d).mkdir(exist_ok=True)
for n in ('RESULTS.md','STATUS.json','source-manifest.json','payload-manifest.json','prepare.py','preflight-pi.sh','stage-backup-pi.sh','deploy-common.py','deploy-pi.py','pause-pi.sh','drain.sh','cutover-guard.sh','enable-pi.sh','unpause-pi.sh','check-standby.sh','restore-standby.sh','postflight.sh','local-postflight.py','rollback-pi.sh','rollback-windows.ps1','stop-helpers.ps1','start-helpers.ps1','install-windows.ps1','new-recording.sh','prepare-postreview.sh','finish-postreview.sh','stop-postreview.sh','retry-263320242.sh','monitor-retry.sh','verify-live-retry.py','final-check.sh','collect.sh','finalize.py','save-results.py'):
 shutil.copy2(P/n,T/n)
for n in ('bundle-verified.json','windows-installed.json','helper-stopped.json','helpers-restarted.json','models-ready.json','local-postflight.json','private-windows-stopped.json','final-source-rollback.json','live-retry-helper-receipt.json','deployed-playback.txt','deployed-labels-refreshed.txt','two-windows-path-confirmations.txt'):
 shutil.copy2(P/'evidence'/n,T/'evidence'/n)
for f in (P/'pi-final/evidence').glob('*.json'):shutil.copy2(f,T/'pi-evidence'/f.name)
for f in (P/'pi-final/postreview').glob('*.json'):shutil.copy2(f,T/'pi-evidence'/('postreview-'+f.name))
c=R/'Notes/Checkpoint-2026-11-29.md';s=c.read_text(encoding='utf-8')
heading='## Controlled Lola deployment — latest checkpoint\n\n'
assert not s.startswith(heading)
block='''Deployed and verified C1.2.129 / H1.0.57 (2026-11-29), Windows W1.1.77 unchanged. All170 tested source pins match installed PC/Pi/repository. Fresh source/configuration rollback plus consistent1,499,971,584-byte SQLite snapshot verified; never restore it over later reviews. Three live PC slots and Pi standby running; automatic zoom, shadow adjustment and35931 recovery fallback OFF. The separate tested route_oriented_locations setting is ON in PC/Pi standby policy and controller environment. No commit requested or made this turn.

New natural Water Bowl263330260 captured after cutover, imported and range-playback verified without clearing review pending. Deployed handlers passed72 copied animal crops /21 confirmations (51 saved), with no mixing/JPEG changes/rescoring. Two actual Windows path confirmations and19 native API confirmations; reviewed Lola label stable after reopening. Private test app/tunnel/API stopped; user review app left open. These older controls are handler checks using validated recorded evidence, not a fresh seven-clip inference run.

Authorized live retry263320242 completed successfully after those gates:24 animal crops, six exact inspected physical paths, three Dogs/three Cats including Lola on rack. Six independent named confirmations on a compact copy of the actual result each finished their own path, without touching other animals/original pixels or rescoring. Person separate. No live identity assignments; Dan can review the original. Final live service checks passed with zero restarts, source pins/flags preserved and idle standby; normal helper submissions accepted, no new failed jobs. Historical failures besides the explicitly authorized target left untouched. Remaining queue is normal backlog, not claimed cleared.

Next: continue normal reviewing, then check Cloud intake, backlog, failures, actual linked-card quality and CPU/throughput. Leave three PC slots and Pi standby running and three excluded features OFF. Commit only when requested. See [LolaDeployment-2026-11-29.md](LolaDeployment-2026-11-29.md) and experiments/deploy-lola-20261129. Earlier offline/not-deployed notes below are historical.

'''
c.write_text(heading+block+s,encoding='utf-8');print('Saved deployment report, bounded evidence and checkpoint; no commit')
