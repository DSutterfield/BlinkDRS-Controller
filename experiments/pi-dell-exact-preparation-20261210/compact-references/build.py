from pathlib import Path
import ast
P=Path(__file__).resolve().parent;R=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller');s=(R/'pc_helper_snapshot.py').read_text()
helper='''
def bounded_type_ids(source,cid,selected_ids):
    """Preserve the exact capped pool, reviewed assets and all old own rows.

    Only the transfer copy shrinks. Original catalog, policy, samples, labels,
    JPEGs and every candidate used by the existing loaders are untouched.
    """
    from pc_helper_inputs import ELIGIBLE,_review_asset
    versions=[r[0]for r in source.execute('SELECT DISTINCT t.model_version FROM subject_type_samples t JOIN clip_detections d USING(detection_id) WHERE '+ELIGIBLE+' AND t.model_version IS NOT NULL ORDER BY t.model_version',(cid,))]
    keep=set()
    for model in versions:
        for kind in('Person','Cat','Dog'):
            keep.update(r[0]for r in source.execute('SELECT t.detection_id FROM subject_type_samples t JOIN clip_detections d USING(detection_id) WHERE '+ELIGIBLE+' AND t.model_version=? AND t.subject_type=? ORDER BY t.detection_id DESC LIMIT ?',(cid,model,kind,2048 if kind=='Cat'else128)))
    _,reviewed=_review_asset();keep.update(r.get('detection_id')for r in reviewed)
    keep.update(r[0]for r in source.execute('SELECT detection_id FROM clip_detections WHERE catalog_id=?',(cid,)))
    return [did for did in selected_ids if did in keep]

'''.replace("else128","else 128")
needle='def export_references(';assert s.count(needle)==1;s=s.replace(needle,helper+needle,1)
needle='        # All selected rows and policies are copied from the same read snapshot.';assert s.count(needle)==1
s=s.replace(needle,"        import os\n        bounded=os.environ.get('BLINK_BOUNDED_TYPE_EXPORT','0')\n        if bounded not in('0','1'):raise ValueError('Invalid bounded Type export setting')\n        if bounded=='1':selected_ids=bounded_type_ids(source,cid,selected_ids)\n"+needle,1)
ast.parse(s);(P/'snapshot_candidate.py').write_text(s);print('Built private bounded-copy selector; every original input query and original catalog stay intact')
