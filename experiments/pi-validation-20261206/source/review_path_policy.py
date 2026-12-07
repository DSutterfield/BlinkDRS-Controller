"""Temporal safeguards for local offline Cat boundary certificates."""
import math

def compatible(members):
    if any('_animal_route_certificate' in t for t in members):
        from animal_review_routes import valid
        return valid(members)
    if any('_cat_alias_certificate' in t for t in members):
        from cat_fragment_alias import valid
        return valid(members)
    rows=sorted(members,key=lambda t:t['first_seen_seconds'])
    for a,b in zip(rows,rows[1:]):
        end,start=a['last_seen_seconds'],b['first_seen_seconds']
        if end<start:continue
        if abs(end-start)>1e-6 or a['subject_type']!='Cat' or b['subject_type']!='Cat':return False
        # Metadata is produced by exclusive-motion recovery, never an ID label.
        proofs=a.get('_review_touch_pairs',[])
        if proofs!=b.get('_review_touch_pairs',[]):return False
        if not isinstance(proofs,list) or len(proofs)>7:return False
        found=False
        for p in proofs:
            if not isinstance(p,dict):return False
            if p.get('left')!=a['key'] or p.get('right')!=b['key']:continue
            at=p.get('seconds')
            if type(at) not in (int,float) or not math.isfinite(at) or abs(at-start)>1e-6:return False
            if p.get('method')=='dense_cat_occupancy':
                from cat_vector_tracker import coverage
                boxes=[p.get(k) for k in ('body_box','left_box','right_box')]
                if any(not isinstance(box,(list,tuple)) or len(box)!=4 or
                       any(type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=16384 for v in box) or
                       box[2]<=box[0] or box[3]<=box[1] for box in boxes):return False
                if boxes[1]!=a.get('box') or boxes[2]!=b.get('first_box'):return False
                confidence=p.get('confidence');samples=p.get('samples')
                if type(confidence) not in (int,float) or not math.isfinite(confidence) or not .35<=confidence<=1:return False
                if type(samples) is not int or not 4<=samples<=400 or p.get('ambiguous') is not False:return False
                if min(coverage(boxes[0],boxes[1]),coverage(boxes[0],boxes[2]))<.7:return False
            else:return False
            found=True
        if not found:return False
    return True
