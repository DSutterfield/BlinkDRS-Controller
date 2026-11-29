"""Human-confirmed Type references; no detector weight training or self-learning."""
import hashlib
import json
import sqlite3
import logging
from identity_store import connect
from identity_analysis import normalized


class ReferencePool(list):
    """Bounded fitting set with separate, human-confirmed support examples."""
    def __init__(self):
        super().__init__();self.support_rows=[]


def _pending(db_path, model):
    with connect(db_path) as conn:
        return [dict(row) for row in conn.execute("""SELECT d.detection_id,d.subject_type,e.crop_jpeg
            FROM clip_detections d JOIN identity_evidence e USING(detection_id)
            LEFT JOIN subject_type_samples t USING(detection_id)
            WHERE d.catalog_id NOT IN (SELECT catalog_id FROM evaluation_excluded_clips)
            AND d.confirmed=1 AND d.detection_id NOT IN (SELECT detection_id FROM subject_analysis_exclusions) AND d.subject_type<>'Unknown' AND (t.detection_id IS NULL OR t.subject_type<>d.subject_type
                OR t.model_version<>?) ORDER BY d.detection_id LIMIT 4""", (model,))]


def _save_reference(db_path, item, vector, model, quality):
    with connect(db_path) as conn:
        # Reserve the writer before checking the current human decision.
        if not conn.in_transaction:conn.execute('BEGIN IMMEDIATE')
        from subject_exclusions import blocked
        if blocked(conn,item['detection_id']):return
        row = conn.execute("""SELECT d.catalog_id,d.subject_type,d.confirmed,e.crop_jpeg
            FROM clip_detections d JOIN identity_evidence e USING(detection_id)
            WHERE d.detection_id=?""", (item['detection_id'],)).fetchone()
        if not row or not row['confirmed'] or row['subject_type'] != item['subject_type'] or row['crop_jpeg'] != item['crop_jpeg']:
            return  # A later human edit wins over work already in flight.
        from evaluation_holdout import blocked
        if blocked(conn,row['catalog_id']):return
        conn.execute("""INSERT INTO subject_type_samples VALUES(?,?,?,?,?,?)
            ON CONFLICT(detection_id) DO UPDATE SET subject_type=excluded.subject_type,
            embedding=excluded.embedding,model_version=excluded.model_version,
            quality_score=excluded.quality_score,crop_hash=excluded.crop_hash""",
            (item['detection_id'],item['subject_type'],
             json.dumps(normalized(vector)) if vector is not None and quality >= .2 else None,
             model,quality,hashlib.sha256(item['crop_jpeg']).hexdigest()))


def busy(error):
    # Extended SQLITE_BUSY / SQLITE_LOCKED codes retain the primary low byte.
    code = getattr(error, 'sqlite_errorcode', None)
    return (code is not None and code & 255 in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED)
            or code is None and str(error).lower() in ('database is locked', 'database table is locked', 'database is busy'))


def pending(db_path, model):
    try:
        return _pending(db_path, model)
    except sqlite3.OperationalError as error:
        if not busy(error):raise
        logging.warning('Type reference scan deferred: catalog is busy')
        return []


def save_reference(db_path, item, vector, model, quality):
    # connect already waits up to five seconds. Defer instead of multiplying
    # that stall with retries. A later worker pass opens a fresh transaction,
    # rechecks human edits/exclusions, and recomputes the still-pending sample.
    try:
        _save_reference(db_path, item, vector, model, quality)
        return True
    except sqlite3.OperationalError as error:
        if not busy(error):raise
        logging.warning('Type reference save deferred: catalog is busy')
        return False


def learn_pending(db_path, models, checkpoint):
    import numpy as np
    for item in pending(db_path, models.pet_version):
        checkpoint()
        crop = models.cv2.imdecode(np.frombuffer(item['crop_jpeg'], dtype=np.uint8), models.cv2.IMREAD_COLOR)
        vector, model, quality = (None, models.pet_version, 0) if crop is None else models.type_embedding(crop)
        # Record unusable images too, so they cannot monopolize the work queue.
        if not save_reference(db_path, item, vector, models.pet_version, quality):
            break  # Do not repeatedly contend with an active human review.


def diverse_cat_references(rows, limit=128):
    """Keep recent Type examples plus visually varied older confirmed Cats.

    Select in Type-feature space; no individual identity matching or labels.
    """
    if len(rows) <= limit:
        return rows
    import numpy as np
    x = np.array([row['vector'] for row in rows])
    selected = list(range(limit//2))
    similarity = np.max(x@x[selected].T,axis=1)
    similarity[selected] = np.inf
    while len(selected) < limit:
        index = int(np.argmin(similarity))
        selected.append(index)
        similarity = np.maximum(similarity,x@x[index])
        similarity[selected] = np.inf
    return [rows[index] for index in selected]


def load_references(db_path, model, exclude_clip, *, read_only=False):
    references = ReferencePool()
    if read_only:
        import sqlite3
        from pathlib import Path
        connection=sqlite3.connect(Path(db_path).resolve().as_uri()+'?mode=ro',uri=True)
        connection.row_factory=sqlite3.Row
        from contextlib import closing
        connection=closing(connection)
    else:connection=connect(db_path)
    with connection as conn:
        excluded_hashes={row[0]for row in conn.execute('SELECT crop_sha256 FROM subject_analysis_exclusions WHERE crop_sha256 IS NOT NULL')}
        for kind in ('Person','Cat','Dog','Vehicle'):
            rows = conn.execute("""SELECT t.*,d.catalog_id FROM subject_type_samples t
                JOIN clip_detections d USING(detection_id)
                WHERE d.catalog_id NOT IN (SELECT catalog_id FROM evaluation_excluded_clips)
                AND d.confirmed=1 AND d.detection_id NOT IN (SELECT detection_id FROM subject_analysis_exclusions) AND d.subject_type=t.subject_type AND t.subject_type=?
                AND t.model_version=? AND t.embedding IS NOT NULL AND t.quality_score>=.2
                AND d.catalog_id<>? ORDER BY t.detection_id DESC LIMIT ?""", (kind,model,exclude_clip,2048 if kind=='Cat' else 128))
            usable = []
            for row in rows:
                try:
                    item = dict(row)
                    item['vector'] = normalized(json.loads(item['embedding']))
                    if kind=='Cat' and len(item['vector'])!=384:
                        continue
                    usable.append(item)
                except (ValueError, TypeError):
                    continue
            references.support_rows.extend(r for r in usable if r['crop_hash']not in excluded_hashes)
            references.extend(diverse_cat_references(usable) if kind=='Cat' else usable)
    return references


def vehicle_supported(references, vector, model):
    """Veto only with two close nonvehicle examples from distinct clips/images.

    Similarity is not a probability. Ambiguous or missing evidence leaves the
    conservative detector decision alone, rather than inventing another Type.
    """
    vector = normalized(vector)
    scores = {}
    vehicle = -1.
    for item in references:
        if item['model_version'] != model or len(item['vector']) != len(vector):
            continue
        score = sum(a*b for a,b in zip(item['vector'],vector))
        if item['subject_type'] == 'Vehicle':
            vehicle = max(vehicle, score)
        elif score >= .92:
            scores.setdefault(item['subject_type'], []).append((score,item['catalog_id'],item['crop_hash']))
    for matches in scores.values():
        for score,clip,image in matches:
            if score-vehicle < .05:
                continue
            if any(other_clip != clip and other_image != image and other_score-vehicle >= .05
                   for other_score,other_clip,other_image in matches):
                return False
    return True
