from pathlib import Path
import json,hashlib,zipfile
P=Path(__file__).resolve().parent;F=P/'pi-final';F.mkdir(exist_ok=True)
with zipfile.ZipFile(P/'deployment-evidence.zip')as z:
 for n in z.namelist():assert(F/n).resolve().is_relative_to(F.resolve())
 z.extractall(F)
f=json.loads((F/'evidence/FINAL.json').read_text());assert f['passed']
local=json.loads((P/'evidence/local-postflight.json').read_text());assert local['passed']
closed=json.loads((P/'evidence/private-windows-stopped.json').read_text());assert all(closed.values())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();m=json.loads((P/'source-manifest.json').read_text());R=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller');H=Path('C:/Users/DanSu/AppData/Local/BlinkDRS/PCHelper');cfg=json.loads((H/'config.json').read_text());old=json.loads((P/'backup-windows/files.json').read_text());bcfg=json.loads((P/'backup-windows/helper-config.json').read_text())
assert cfg['enabled']and cfg['max_slots']==3 and cfg['version']=='1.0.57'and cfg['source_sha256']==m and cfg['route_oriented_locations'];assert bcfg['version']=='1.0.56'
for n,h in m.items():assert sha(R/n)==h==sha(H/'versions/1.0.0/source'/n),n
for n,h in old.items():
 if h is not None:assert sha(P/'backup-windows'/n)==h==bcfg['source_sha256'][n.removeprefix('helper/source/')]
 else:assert n.removeprefix('helper/source/')not in bcfg['source_sha256']
assert sha(P/'release.zip')=='592034bb639625cf1b9bdab573be54ff88054566b17f9bb942bcd94faef3700b'
(P/'evidence/final-source-rollback.json').write_text(json.dumps(dict(passed=True,pins=170,modified_backup_files=sum(h is not None for h in old.values()),new_files=sum(h is None for h in old.values()),backup_helper='1.0.56',deployed_helper='1.0.57'),indent=2))
quality=json.loads((F/'postreview/quality.json').read_text());retry=f['retry_confirmations'];record=json.loads((F/'evidence/new-recording.json').read_text());rollback=json.loads((F/'evidence/rollback-verified.json').read_text());receipt=json.loads((P/'evidence/live-retry-helper-receipt.json').read_text());assert receipt['catalog_id']==40078 and receipt['receipt']['status']=='accepted'and not receipt['receipt']['duplicate']
table='\n'.join('| '+r['clip_number']+' | '+str(r['animal_crops'])+' | '+str(r['animal_cards'])+' |'for r in quality['clips'])
report=f'''# Controlled Lola/path deployment — November 29, 2026

Deployed and verified **Controller 1.2.129 / PC helper 1.0.57**, dated 2026-11-29. Windows 1.1.77 (2026-11-23) unchanged. Three PC slots and Pi standby remain running. Automatic zoom, shadow adjustment and the 35931 recovery fallback remain OFF. The separate tested route_oriented_locations setting is ON for PC analysis and Pi standby. No commit was requested or made.

## Bundle and rollback

All 170 tested runtime source pins match the installed PC, Pi and repository. Release ZIP SHA256: 592034bb639625cf1b9bdab573be54ff88054566b17f9bb942bcd94faef3700b. Nineteen PC source files changed: eleven original files backed up, eight newly added. Existing models, CPU runtime, renderer and Windows app retained and verified. No product-source changes during deployment. The exact candidate previously passed 278 regressions and a fresh packaged Windows/Pi analysis of 263320242; older controls use validated recorded analyses.

Fresh Windows source/configuration rollback and Pi source/configuration/policy/unit backup verified. Consistent Pi catalog snapshot: {rollback['catalog_bytes']} bytes, SQLite quick_check OK, SHA256 {rollback['catalog_sha256']}. Pi backup directory: /home/dan/BlinkDVR/.deployment-checks/deploy-lola-20261129/backup-pi. Local backup: this report's backup-windows directory. Source rollback preserves current catalog/reviews; **never restore the snapshot over later reviews**. No rollback needed.

## Controlled cutover

Paused new claims, stopped idle standby, drained existing jobs, stopped the old PC supervisor, and checked no active Live View/manual recording or remaining old helper processes before replacement. Protected human reviews, confirmed evidence, identity profiles, learning samples, exclusions and holdouts matched before/after cutover. Restored normal three-model PC startup before releasing claims, then restored idle standby. Initial absent leases were startup timing, resolved by waiting for actual leases. No human decisions or original recordings were changed by source deployment.

Final PC supervisor {local['status']['pid']}; workers {', '.join(str(v['pid'])for v in local['status']['slots'].values())}. DVR, identity and standby services active with zero restarts. Pi standby state standby, model_process_started=false. Runtime source hashes, helper contract animal-route-replay-v5, oriented-location setting and all three disabled feature flags verified on PC/Pi/standby policy.

## Recording and reviews

Natural Water Bowl **{record['clip_number']}**, captured after cutover at 2:58:16 PM CST, imported with {record['bytes']} original bytes. Native video Range request returned206/valid MP4, and playback access preserved review state. This intake check did not require a walk. It does not by itself claim this particular new clip's analysis completed.

Deployed review handlers on seven private copied controls passed:

| Clip | Animal crops | Confirmations |
|---|---:|---:|
{table}

72 crops required21 confirmations:51 fewer than per-crop review. Two real Windows Confirm/Change clicks completed the main Dog4 and Cat8 paths; nineteen native API actions completed the remaining animal paths. Other individuals and original JPEGs stayed unchanged; accepted paths invoked zero rescoring. Separate Review Clip actions tested completion of copies with pending Person entries. Full main playback finished and preserved pending state. After reopening, Lola's reviewed Cat label and the three separate Dog/two other Cat paths were stable. Actual live confirmed labels were stable on repeated reads. Copied app, tunnel and private review API stopped; original user review app left open. These handler checks are not fresh inference of all seven clips or proof every automatic name is right.

## Authorized live retry 263320242

Retried only after recording and review gates passed. The deployed helper completed and Pi accepted its actual result once, duplicate=false, in {receipt['seconds']:.1f} seconds (18.5 minutes including submission/validation, under normal three-slot load). It contains24 animal crops on **six separate paths: three Dogs and three Cats**, including Lola on the rack; Person remains separate. Exact source-key membership and Type match the independently inspected physical control, including Stubby and the bucket tabby. The actual stored crop contact sheet was visually inspected after acceptance. Six distinct named confirmations on a compact copy of this actual live result each finish their own path; other rows/JPEGs unchanged and zero rescoring. No live identity confirmations or training assignments were made by this check. The original clip remains available for Dan's review.

Final queue snapshot: {f['jobs']}. Normal updated helper submissions were accepted after cutover, without duplicate submission; no new failed-analysis entries in the final check. Historical failures besides the explicitly requested retry were left untouched. A remaining backlog is not a claim of stalled intake or cleared work. No sustained speed/CPU gain is claimed from deployment checks.

## Next checkpoint

Continue normal reviewing with three PC slots and idle Pi standby; keep the three excluded features off. Check Cloud intake, backlog, new failures and real card quality after normal running. Inspect 263320242 in the live app; future automatic names remain reviewable. Source changes are uncommitted. Evidence is in this directory's evidence and pi-final; catalog backups, credentials, videos and galleries remain outside repository metadata.
'''
(P/'RESULTS.md').write_text(report,encoding='utf-8');(P/'STATUS.json').write_text(json.dumps(dict(phase='Deployed and verified',controller='1.2.129',helper='1.0.57',source_pins=170,three_pc_slots=True,pi_standby=True,excluded_features_off=True,retry='263320242',retry_done=True,animal_cards=6,confirmation_copy_passed=True,committed=False,next='Normal reviews and overnight monitoring'),indent=2),encoding='utf-8')
print('Final deployment evidence, source/rollback verification and report saved')
