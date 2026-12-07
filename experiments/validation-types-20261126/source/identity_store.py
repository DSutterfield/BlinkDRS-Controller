"""Local identity metadata, independent of recording source and Blink Cloud."""
import sqlite3
from contextlib import contextmanager


def ensure_identities(conn):
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS identities (
        identity_id INTEGER PRIMARY KEY, name TEXT NOT NULL COLLATE NOCASE,
        subject_type TEXT NOT NULL CHECK(subject_type IN ('Person','Cat','Dog')),
        active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
        notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(name, subject_type));
    CREATE TABLE IF NOT EXISTS clip_detections (
        detection_id INTEGER PRIMARY KEY,
        catalog_id INTEGER NOT NULL REFERENCES clips(id) ON DELETE CASCADE,
        identity_id INTEGER REFERENCES identities(identity_id),
        subject_type TEXT NOT NULL CHECK(subject_type IN ('Person','Cat','Dog','Vehicle','Unknown')),
        confidence REAL CHECK(confidence BETWEEN 0 AND 1),
        first_seen_seconds REAL CHECK(first_seen_seconds >= 0),
        last_seen_seconds REAL CHECK(last_seen_seconds >= first_seen_seconds),
        confirmed INTEGER NOT NULL DEFAULT 0 CHECK(confirmed IN (0,1)),
        confirmed_at TEXT, model_version TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
    CREATE INDEX IF NOT EXISTS detections_clip ON clip_detections(catalog_id);
    CREATE TABLE IF NOT EXISTS clip_unknown_motion (
        catalog_id INTEGER PRIMARY KEY REFERENCES clips(id) ON DELETE CASCADE,
        confirmed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS identity_samples (
        sample_id INTEGER PRIMARY KEY,
        identity_id INTEGER NOT NULL REFERENCES identities(identity_id),
        detection_id INTEGER REFERENCES clip_detections(detection_id) ON DELETE SET NULL,
        embedding BLOB, model_version TEXT, quality_score REAL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
    """)
    from identity_vehicle_migration import ensure_vehicle_subjects
    ensure_vehicle_subjects(conn)
    from identity_unknown_migration import ensure_unknown_subjects
    ensure_unknown_subjects(conn)
    from reference_photos import ensure_photos
    ensure_photos(conn)
    from identity_analysis import ensure_analysis
    ensure_analysis(conn)
    from evaluation_holdout import ensure_holdouts
    ensure_holdouts(conn)
    from cat_review_cache import ensure as ensure_review_cache
    ensure_review_cache(conn)
    from subject_exclusions import ensure as ensure_subject_exclusions
    ensure_subject_exclusions(conn)
    from pc_helper_revisions import ensure as ensure_helper_revisions
    ensure_helper_revisions(conn)
    from working_identity import ensure as ensure_working
    ensure_working(conn)
    from identity_paths import ensure as ensure_paths
    ensure_paths(conn)
    from dog_review_cache import ensure as ensure_dog_review_cache
    ensure_dog_review_cache(conn)
    from name_first_review_config import enabled as name_first_enabled
    if name_first_enabled():
        from name_first_review import ensure as ensure_name_first
        ensure_name_first(conn)
    # Notify existing Windows clients after a committed label change.
    if conn.execute("SELECT 1 FROM sqlite_master WHERE name='catalog_notifications'").fetchone():
        for event in ('INSERT', 'UPDATE', 'DELETE'):
            conn.execute(f"""CREATE TRIGGER IF NOT EXISTS identities_notify_{event.lower()}
                AFTER {event} ON clip_detections BEGIN
                UPDATE catalog_notifications SET revision=revision+1 WHERE id=1; END""")
            conn.execute(f"""CREATE TRIGGER IF NOT EXISTS unknown_motion_notify_{event.lower()}
                AFTER {event} ON clip_unknown_motion BEGIN
                UPDATE catalog_notifications SET revision=revision+1 WHERE id=1; END""")
            conn.execute(f"""CREATE TRIGGER IF NOT EXISTS profiles_notify_{event.lower()}
                AFTER {event} ON identities BEGIN
                UPDATE catalog_notifications SET revision=revision+1 WHERE id=1; END""")


@contextmanager
def connect(db_path, timeout=5):
    conn = sqlite3.connect(db_path, timeout=timeout)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys=ON')
    try:
        ensure_identities(conn)
        with conn:
            yield conn
    finally:
        conn.close()


def list_identities(db_path):
    with connect(db_path) as conn:
        return [dict(row) for row in conn.execute(
            'SELECT * FROM identities WHERE active=1 ORDER BY name, subject_type')]


def create_identity(db_path, name, subject_type):
    name = name.strip()
    if not name or len(name) > 100 or subject_type not in ('Person', 'Cat', 'Dog'):
        raise ValueError('Enter a name (1–100 characters) and Person, Cat, or Dog.')
    with connect(db_path) as conn:
        conn.execute('INSERT OR IGNORE INTO identities(name,subject_type) VALUES(?,?)',
                     (name, subject_type))
        return dict(conn.execute('SELECT * FROM identities WHERE name=? AND subject_type=?',
                                 (name, subject_type)).fetchone())


def update_identity(db_path, identity_id, name, subject_type):
    """Keep the stable identity key; all clip names are joined from this table."""
    name = name.strip()
    if not name or len(name) > 100 or subject_type not in ('Person', 'Cat', 'Dog'):
        raise ValueError('Enter a name (1–100 characters) and Person, Cat, or Dog.')
    with connect(db_path) as conn:
        current = conn.execute('SELECT * FROM identities WHERE identity_id=? AND active=1', (identity_id,)).fetchone()
        if current is None:
            raise LookupError('Identity profile not found.')
        duplicate = conn.execute('SELECT identity_id FROM identities WHERE name=? AND subject_type=? AND identity_id<>?', (name,subject_type,identity_id)).fetchone()
        if duplicate:
            raise ValueError('Another identity already uses that name and type. Choose a different name; profiles are not merged.')
        conn.execute('UPDATE identities SET name=?,subject_type=? WHERE identity_id=?', (name,subject_type,identity_id))
        if current['subject_type'] != subject_type:
            conn.execute('DELETE FROM identity_samples WHERE identity_id=?', (identity_id,))
            conn.execute("UPDATE identity_photos SET state='pending',message='Type changed; waiting for bAI',sample_id=NULL WHERE identity_id=?", (identity_id,))
            conn.execute('UPDATE clip_detections SET identity_id=NULL WHERE identity_id=? AND confirmed=0', (identity_id,))
            conn.execute('UPDATE clip_detections SET subject_type=? WHERE identity_id=?', (subject_type,identity_id))
            conn.execute("UPDATE identity_evidence SET similarity=NULL,embedding=NULL,embedding_model='manual-pending' WHERE detection_id IN (SELECT detection_id FROM clip_detections WHERE identity_id=?)", (identity_id,))
        return dict(conn.execute('SELECT * FROM identities WHERE identity_id=?', (identity_id,)).fetchone())


def delete_identity(db_path, identity_id):
    """Forget a profile and references while retaining clip subjects as Unknown."""
    with connect(db_path) as conn:
        if not conn.execute('SELECT 1 FROM identities WHERE identity_id=?',
                            (identity_id,)).fetchone():
            raise LookupError('Identity profile not found.')
        conn.execute('DELETE FROM identity_photos WHERE identity_id=?', (identity_id,))
        conn.execute('DELETE FROM identity_samples WHERE identity_id=?', (identity_id,))
        conn.execute('UPDATE identity_evidence SET similarity=NULL WHERE detection_id IN '
                     '(SELECT detection_id FROM clip_detections WHERE identity_id=?)', (identity_id,))
        conn.execute('UPDATE clip_detections SET identity_id=NULL WHERE identity_id=?', (identity_id,))
        conn.execute('DELETE FROM identities WHERE identity_id=?', (identity_id,))
        return {'deleted': True, 'identity_id': identity_id}


def clip_identities(conn, catalog_id, *, promote=False):
    rows = [dict(row) for row in conn.execute("""SELECT d.*, CASE WHEN i.active=1 THEN i.name END AS name, e.similarity,
        CASE WHEN e.crop_jpeg IS NOT NULL THEN 1 ELSE 0 END AS crop_available
        FROM clip_detections d LEFT JOIN identities i USING(identity_id)
        LEFT JOIN identity_evidence e USING(detection_id)
        WHERE d.catalog_id=? ORDER BY d.detection_id""", (catalog_id,))]
    for row in rows:
        row["confirmed"] = bool(row["confirmed"])
        row["crop_available"] = bool(row["crop_available"])
    from cat_review_cache import attach
    attach(conn,rows)
    from dog_review_config import enabled as dog_pilot
    if dog_pilot():
        from dog_review_cache import attach as attach_dog
        attach_dog(conn,rows)
    from name_first_review_config import enabled as name_first_enabled
    if name_first_enabled():
        from name_first_review import attach as attach_name_first
        attach_name_first(conn,rows)
    excluded={r[0] for r in conn.execute("SELECT detection_id FROM subject_analysis_exclusions")}
    for row in rows:
        row["analysis_excluded"]=row["detection_id"] in excluded
        row["review_required"]=not row["confirmed"] and not row["analysis_excluded"] and not bool(row.get("name"))
        if row.get("suggestion_tier")=="probable" and row["review_required"] and not promote:
            # An unresolved Type still needs a human even with a name hint.
            row["suggestion_tier"]="possible"
    from identity_paths import attach as attach_paths
    attach_paths(conn,catalog_id,rows)
    if not rows:
        marked = conn.execute('SELECT 1 FROM clip_unknown_motion WHERE catalog_id=?', (catalog_id,)).fetchone()
        analyzed = conn.execute("SELECT 1 FROM identity_analysis_jobs WHERE catalog_id=? AND state='done'", (catalog_id,)).fetchone()
        if marked or analyzed:
            rows.append({'detection_id': 0, 'identity_id': None,
                         'name': 'Unknown Motion / No Visible Subject', 'subject_type': 'Motion',
                         'confirmed': bool(marked), 'review_required': not bool(marked), 'crop_available': False,
                         'first_seen_seconds': None, 'last_seen_seconds': None, 'similarity': None})
    return rows


def mark_unknown_motion(db_path, catalog_id):
    with connect(db_path) as conn:
        require_clip(conn, catalog_id)
        if conn.execute('SELECT 1 FROM clip_detections WHERE catalog_id=?', (catalog_id,)).fetchone():
            raise ValueError('Remove the subject labels before marking no visible subject.')
        conn.execute('INSERT OR IGNORE INTO clip_unknown_motion(catalog_id) VALUES(?)', (catalog_id,))
        from clip_review_state import complete_identity_review
        complete_identity_review(conn,catalog_id)
        return clip_identities(conn, catalog_id)


def get_clip_identities(db_path, catalog_id):
    with connect(db_path) as conn:
        require_clip(conn, catalog_id)
        from working_identity import accept
        for label in clip_identities(conn, catalog_id, promote=True):
            if label.get("suggestion_tier")=="probable":
                accept(conn,label["detection_id"],label)
        # Detailed playback/editor reads prioritize stale hints, without scoring
        # or reanalyzing recordings on this request. List reads remain read-only.
        from dog_review_config import enabled as dog_pilot
        if dog_pilot():
            from dog_review_cache import request_review
            request_review(conn, catalog_id)
        from name_first_review import request_review as request_name_first
        request_name_first(conn, catalog_id)
        return clip_identities(conn, catalog_id)


def get_clip_identity_snapshot(db_path, catalog_id):
    """Refresh hints, then bind labels and analysis state to one stable read.

    Legacy label-only reads cannot tell an empty failed/pending result from a
    completed no-detection result. data_version detects concurrent commits even
    when the cache schema helpers end a read transaction internally.
    """
    get_clip_identities(db_path, catalog_id)
    with connect(db_path) as conn:
        require_clip(conn, catalog_id)
        from clip_review_state import ensure as ensure_reviews
        ensure_reviews(conn)
        conn.commit()  # Finish migration before the concurrent read snapshot.
        for _ in range(3):
            before=conn.execute('PRAGMA data_version').fetchone()[0]
            labels=clip_identities(conn,catalog_id)
            row=conn.execute('SELECT state,message FROM identity_analysis_jobs WHERE catalog_id=?',(catalog_id,)).fetchone()
            after=conn.execute('PRAGMA data_version').fetchone()[0]
            if before==after:
                return dict(labels=labels,reviewed=conn.execute('SELECT 1 FROM clip_reviews WHERE catalog_id=?',(catalog_id,)).fetchone()is not None,analysis_state=row['state'] if row else None,
                            analysis_message=row['message'] if row else '',identity_revision=after)
    raise sqlite3.OperationalError('Identity snapshot changed during refresh; retry')


def require_clip(conn, catalog_id):
    if not conn.execute('SELECT 1 FROM clips WHERE id=? AND local_present=1',
                        (catalog_id,)).fetchone():
        raise LookupError('Locally available clip not found.')


def assign_identity(db_path, catalog_id, identity_id, subject_type, detection_id=None, path_key=None):
    """Explicit human assignment/correction. No fabricated confidence or training sample."""
    if subject_type not in ('Person', 'Cat', 'Dog', 'Vehicle', 'Unknown'):
        raise ValueError('Invalid subject type.')
    if subject_type in ('Vehicle','Unknown') and identity_id is not None:
        raise ValueError('Vehicle and Unknown Type do not support named profiles.')
    with connect(db_path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        require_clip(conn, catalog_id)
        if identity_id is not None:
            identity = conn.execute('SELECT * FROM identities WHERE identity_id=? AND active=1',
                                    (identity_id,)).fetchone()
            if identity is None or identity['subject_type'] != subject_type:
                raise ValueError('Choose an active identity of the same subject type.')
        targets=[detection_id]
        if path_key is not None:
            from identity_paths import members
            targets=members(conn,catalog_id,path_key)
            if detection_id is None or detection_id not in targets:
                raise ValueError('The linked path changed. Refresh and review it again.')
        conn.execute('DELETE FROM clip_unknown_motion WHERE catalog_id=?', (catalog_id,))
        if detection_id is None:
            # Repeated Add/Confirm does not create duplicate whole-clip manual labels.
            existing = conn.execute("""SELECT detection_id FROM clip_detections WHERE
                catalog_id=? AND identity_id IS ? AND subject_type=? AND confirmed=1
                AND first_seen_seconds IS NULL""", (catalog_id, identity_id, subject_type)).fetchone()
            if existing is None:
                conn.execute("""INSERT INTO clip_detections
                    (catalog_id,identity_id,subject_type,confirmed,confirmed_at,model_version)
                    VALUES(?,?,?,1,CURRENT_TIMESTAMP,'manual')""", (catalog_id, identity_id, subject_type))
        else:
            for detection_id in targets:
                result = conn.execute("""UPDATE clip_detections SET identity_id=?, subject_type=?,
                    confirmed=1, confirmed_at=CURRENT_TIMESTAMP WHERE catalog_id=? AND detection_id=?""",
                    (identity_id, subject_type, catalog_id, detection_id))
                if result.rowcount != 1:
                    raise LookupError('Detection not found for this clip.')
                # Explicit Confirm / Change restores this crop to normal use.
                conn.execute("DELETE FROM subject_analysis_exclusions WHERE detection_id=?",(detection_id,))
                # A corrected label invalidates old reference samples for this detection.
                conn.execute('DELETE FROM identity_samples WHERE detection_id=?', (detection_id,))
                from identity_analysis import learn_confirmed
                learn_confirmed(conn, detection_id)
                # A linked subject replaces the redundant whole-clip label for that name.
                if identity_id is not None and conn.execute(
                        'SELECT 1 FROM identity_evidence WHERE detection_id=? AND crop_jpeg IS NOT NULL',
                        (detection_id,)).fetchone():
                    redundant = "catalog_id=? AND identity_id=? AND subject_type=? AND first_seen_seconds IS NULL AND detection_id<>?"
                    args = (catalog_id, identity_id, subject_type, detection_id)
                    conn.execute('DELETE FROM identity_samples WHERE detection_id IN '
                                 '(SELECT detection_id FROM clip_detections WHERE ' + redundant + ')', args)
                    conn.execute('DELETE FROM clip_detections WHERE ' + redundant, args)
        from clip_review_state import complete_identity_review
        complete_identity_review(conn,catalog_id)
        return clip_identities(conn, catalog_id)


def remove_detection(db_path, catalog_id, detection_id):
    with connect(db_path) as conn:
        require_clip(conn, catalog_id)
        if detection_id == 0:
            conn.execute('DELETE FROM clip_unknown_motion WHERE catalog_id=?', (catalog_id,))
            conn.execute("DELETE FROM identity_analysis_jobs WHERE catalog_id=? AND state='done'", (catalog_id,))
            return clip_identities(conn, catalog_id)
        conn.execute('INSERT OR IGNORE INTO identity_rejections SELECT catalog_id,detection_key FROM identity_evidence WHERE catalog_id=? AND detection_id=?', (catalog_id,detection_id))
        conn.execute('DELETE FROM identity_samples WHERE detection_id IN '
                     '(SELECT detection_id FROM clip_detections WHERE catalog_id=? AND detection_id=?)',
                     (catalog_id, detection_id))
        if conn.execute('DELETE FROM clip_detections WHERE catalog_id=? AND detection_id=?',
                        (catalog_id, detection_id)).rowcount != 1:
            raise LookupError('Detection not found for this clip.')
        from clip_review_state import complete_identity_review
        complete_identity_review(conn,catalog_id)
        return clip_identities(conn, catalog_id)

