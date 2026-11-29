"""Cross-check weak singleton Dog locations on three original source views.

Identity similarity alone does not prove that a location contains an animal.
Cats, accepted decisions, strong detections and observed paths are protected.
"""
import numpy as np
import math


def screen(tracks, models, presence, checkpoint=lambda: None, video=None, *, allow_unknown=False, allow_dogs=True):
    from cat_proposals import MODEL_SHA256
    from animal_detail_models import MODEL_SHA256 as DETAIL_SHA256
    from cat_vector_tracker import coverage
    base = getattr(models, 'models', models)
    local = getattr(base, 'cat_proposal_detector', None)
    detail = getattr(models, 'detail', None)
    if (getattr(local, 'version', None) != 'yolo11s-cat-onnx-v1:' + MODEL_SHA256
            or getattr(detail, 'version', None) != 'fasterrcnn-mobilenet-v3-large-fpn:' + DETAIL_SHA256):
        return tracks, []
    rejected, audit = set(), []
    saved_people = getattr(local, 'people', None)
    reader = None
    try:
        for track in tracks:
            unresolved = allow_unknown and track.get('subject_type') == 'Unknown' and ':Cat:' in track.get('key', '')
            if (not (allow_dogs and track.get('subject_type') == 'Dog' or unresolved) or track.get('confirmed')
                    or track.get('identity_id') is not None or track.get('analysis_excluded')
                    or track.get('_review_link_keys') or track.get('confidence', 1) >= .75
                    or track.get('first_seen_seconds') != track.get('last_seen_seconds')
                    or not isinstance(track.get('first_seen_seconds'), (int, float))
                    or not track.get('review_crop_box')):
                continue
            anchor = track['review_crop_box']
            views, seen = [], set()
            for view in [dict(seconds=track.get('crop_seconds'), crop_jpeg=track.get('crop_jpeg'), box=anchor)] + list(track.get('views', [])):
                jpeg, at = view.get('crop_jpeg'), view.get('seconds')
                if not jpeg or not isinstance(at, (int, float)) or (jpeg, at) in seen:
                    continue
                seen.add((jpeg, at))
                views.append(dict(view, box=view.get('box') or anchor))
            if not views or len(views) > 8:
                continue
            if any(min(coverage(v['box'], anchor), coverage(anchor, v['box'])) < .75 for v in views):
                continue
            if len(views) < 3 and video is not None:
                from identity_video_decode import ExactFrameReader
                from portable_video import preview
                if reader is None:
                    reader = ExactFrameReader(video, models.cv2, checkpoint)
                fps = reader.capture.get(models.cv2.CAP_PROP_FPS)
                count = round(reader.capture.get(models.cv2.CAP_PROP_FRAME_COUNT))
                from portable_video import plan_frames
                if not getattr(reader,'_reading_started',False):
                    selected=set()
                    for candidate in tracks:
                        uncertain=allow_unknown and candidate.get('subject_type')=='Unknown'and ':Cat:'in candidate.get('key','')
                        if (not(allow_dogs and candidate.get('subject_type')=='Dog'or uncertain)or
                                candidate.get('confirmed')or candidate.get('identity_id')is not None or
                                candidate.get('analysis_excluded')or candidate.get('_review_link_keys')or
                                candidate.get('confidence',1)>=.75 or
                                candidate.get('first_seen_seconds')!=candidate.get('last_seen_seconds')):continue
                        times=[candidate.get('crop_seconds')]+[v.get('seconds')for v in candidate.get('views',[])]
                        for seconds in times:
                            if not isinstance(seconds,(int,float))or not math.isfinite(seconds):continue
                            seed=round(seconds*fps)
                            selected.update(max(0,min(count-1,seed+round(delta*fps)))for delta in(-.75,.75,1.5))
                    plan_frames(reader,sorted(selected))
                at = round(views[0]['seconds'] * fps)
                indices = sorted({max(0, min(count - 1, at + round(delta * fps))) for delta in (-.75, .75, 1.5)} - {at})
                for index in indices:
                    if any(abs(index / fps - v['seconds']) < .5 for v in views):
                        continue
                    checkpoint()
                    image = reader.read(index)
                    a, b, c, d = map(round, anchor)
                    h, w = image.shape[:2]
                    if not 0 <= a < c <= w or not 0 <= b < d <= h:
                        continue
                    ok, encoded = models.cv2.imencode('.jpg', preview(models.cv2, image[b:d, a:c]), [models.cv2.IMWRITE_JPEG_QUALITY, 85])
                    if ok:
                        views.append(dict(seconds=index / fps, crop_jpeg=encoded.tobytes(), box=anchor, source_sample=True))
                    if len(views) >= 3:
                        break
            if len(views) < 3 or max(v['seconds'] for v in views) - min(v['seconds'] for v in views) < 1:
                continue
            supported = False
            for view in views:
                checkpoint()
                info = presence(view['crop_jpeg'])
                if info.get('person_veto') or info.get('quality_score', 0) < .2:
                    supported = True
                    break
                if unresolved:
                    ranks=info.get('type_ranks', [])
                    # Missing reference evidence is not negative evidence. Any
                    # independent animal support protects a fuzzy Unknown Cat.
                    if len(ranks)!=3 or info.get('animal_supported') or any(
                            r.get('subject_type') in ('Cat','Dog') and
                            len(r.get('independent_similarities',[]))>=2 and
                            r['independent_similarities'][1]>=.50 for r in ranks):
                        supported=True
                        break
                crop = models.cv2.imdecode(np.frombuffer(view['crop_jpeg'], np.uint8), 1)
                if crop is None or min(crop.shape[:2]) < 48:
                    supported = True
                    break
                animals = local.detect(crop)
                if animals or getattr(local, 'people', []) or getattr(local, 'pet_support', 1) >= .05:
                    supported = True
                    break
                from PIL import Image
                tensor = detail.transform(Image.fromarray(models.cv2.cvtColor(crop, models.cv2.COLOR_BGR2RGB)))
                with base.torch.inference_mode():
                    rows = detail.detector([tensor])[0]
                if any((int(label) in (17, 18) and float(score) >= .10)
                       or (int(label) in range(19, 26) and float(score) >= .55)
                       or (int(label) == 1 and float(score) >= .80)
                       for label, score in zip(rows['labels'], rows['scores'])):
                    supported = True
                    break
            if not supported:
                rejected.add(track['key'])
                audit.append(dict(keys=[track['key']], reason=('Unresolved singleton Cat proposal' if unresolved else 'Weak singleton Dog location')+' contradicted by both pinned detectors in three original source views', checked_views=len(views), source_samples=sum(bool(v.get('source_sample')) for v in views)))
    finally:
        if reader is not None:
            reader.close()
        if saved_people is not None:
            local.people = saved_people
    return [t for t in tracks if t['key'] not in rejected], audit
