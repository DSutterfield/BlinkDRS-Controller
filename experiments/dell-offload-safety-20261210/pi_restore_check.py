"""Private cross-host restored-output scoring 1.0.0; no pixels or live writes.

Input hashes come from the operator's pinned Dell native diagnostic run over
the existing authenticated SMB/SSH connections. This is NOT production role
provisioning and does not establish an independent privileged Dell service.
"""
from pathlib import Path
from contextlib import closing
import os, sys, json, sqlite3, re, time
P = Path(__file__).resolve().parent
sys.path[:0] = [str(P), '/home/dan/BlinkDRS-Controller']
F = Path('/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210/fixture')
os.environ.update(json.loads((P/'route-flags.json').read_text()))
os.environ.update(OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1')
import cv2
cv2.setNumThreads(1)
from pc_helper_wire import canonical, sha, encode_rows
from pc_helper_inputs import publication_context, clip_context, validate_reference_guard
from identity_analysis import prepare_detections, publish_prepared
from handoff_boundary import restore

cid = int(sys.argv[1]); C = P/'incoming'/str(cid); result = json.loads((C/'native-result.json').read_text())
pins = json.loads((C/'input-hashes.json').read_text())
assert result['passed'] and result['catalog_id'] == cid and result['restored_preparation_exact'] and result['restored_publication_exact']
assert all(sha((C/n).read_bytes()) == h for n, h in pins.items())
golden = json.loads((C/'golden-pi-result.json').read_text())
rows = json.loads((C/'recovered-values.json').read_text()); caps = json.loads((C/'capabilities.json').read_text())
assert sha(canonical(rows)) == result['recovered_sha256'] == golden['recovered_sha256']
m = json.loads((F/str(cid)/'manifest.json').read_text()); packet = json.loads((F/str(cid)/'pending-result.json').read_text())
assert packet['manifest_sha256'] == sha(canonical(m)) and sha((F/str(cid)/'pending-result.json').read_bytes()) == result['packet_sha256']
db = F/'scoring.sqlite'; started = time.time(); out = dict(catalog_id=cid, passed=False)
def pubrows(c, dids):
    result = {}
    for table, in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"):
        assert re.fullmatch('[A-Za-z_][A-Za-z0-9_]*', table)
        cols = [r[1] for r in c.execute('PRAGMA table_info('+table+')')]
        if 'detection_id' in cols: where='detection_id IN('+','.join('?' for _ in dids)+')'; args=dids
        elif 'catalog_id' in cols: where='catalog_id=?'; args=(cid,)
        else: continue
        def value(v): return dict(bytes_sha256=sha(v), bytes=len(v)) if isinstance(v, bytes) else v
        result[table] = sorted([{k:value(r[k]) for k in r.keys() if k not in ('created_at','updated_at')} for r in c.execute('SELECT * FROM '+table+' WHERE '+where, args)], key=canonical)
    return result
with closing(sqlite3.connect(db.as_uri()+'?mode=ro', uri=True, timeout=2)) as c:
    c.row_factory = sqlite3.Row; before = publication_context(c)
    assert before == golden['publication_context_sha256'] == result['publication_context_sha256']
    assert clip_context(c,cid) == m['clip_context_sha256'] and validate_reference_guard(c,cid,m['reference_guard'])
    assert c.execute('SELECT COUNT(*) FROM clip_detections WHERE catalog_id=?',(cid,)).fetchone()[0] == 0
    restored = restore(dict(rows=rows, capabilities=caps),packet,c,m['video_sha256'])
    assert canonical(encode_rows(restored,True)) == canonical(rows)
    prepared = prepare_detections(c,cid,restored,fingerprint=m['video_sha256'])
    values = [dict(item=encode_rows([item],True)[0],identity_id=iid,similarity=similarity,ranks=ranks,cat_review=item.get('_cat_review'),dog_review=item.get('_dog_review')) for item,iid,similarity,ranks in prepared]
    out['prepared_exact_original_pi'] = sha(canonical(values)) == golden['prepared_sha256']
    assert out['prepared_exact_original_pi'], 'Restored cross-host capabilities changed original Pi preparation'
with closing(sqlite3.connect(db,timeout=2)) as c:
    c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); c.execute('SAVEPOINT private_handoff')
    try:
        publish_prepared(c,cid,m['video_sha256'],restored,prepared)
        dids=[r[0] for r in c.execute('SELECT detection_id FROM clip_detections WHERE catalog_id=?',(cid,))]
        out['publication_exact_original_pi'] = sha(canonical(pubrows(c,dids))) == golden['publication_sha256']
        assert out['publication_exact_original_pi'], 'Restored cross-host capabilities changed original Pi publication'
    finally:
        c.execute('ROLLBACK TO private_handoff'); c.execute('RELEASE private_handoff')
    assert publication_context(c) == before
    assert c.execute('SELECT COUNT(*) FROM clip_detections WHERE catalog_id=?',(cid,)).fetchone()[0] == 0
out.update(passed=True,groups=len(caps['groups']),decisions=len(caps['decisions']),seconds=time.time()-started,private_publication_rolled_back=True,no_live_catalog_opened=True,no_pixel_replay=True)
cg=Path('/sys/fs/cgroup')/(Path('/proc/self/cgroup').read_text().split('0::',1)[1].strip().lstrip('/'))
out['limits']={n:(cg/n).read_text().strip() for n in ('cpu.max','memory.max','memory.swap.max','memory.peak','memory.events')}
out['opencv_threads']=cv2.getNumThreads();assert out['opencv_threads']==1
(C/'pi-restoration-result.json').write_text(json.dumps(out,indent=2)); print(json.dumps(out),flush=True)
