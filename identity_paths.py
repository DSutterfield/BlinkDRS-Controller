"""Persist validated review-path membership without combining crop evidence."""
import hashlib


def ensure(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS identity_path_members (
        detection_id INTEGER PRIMARY KEY REFERENCES clip_detections ON DELETE CASCADE,
        path_key TEXT NOT NULL)""")
    conn.execute("CREATE INDEX IF NOT EXISTS identity_path_key ON identity_path_members(path_key)")


def publish(conn, catalog_id, fingerprint, observations):
    from review_link_pilot import enabled, publication_sources, scoring_item
    if not enabled():
        return
    observations = publication_sources(conn,catalog_id,fingerprint,observations)
    groups = set()
    for item in observations:
        from animal_review_routes import group_for
        if group_for(item,observations) or scoring_item(item,observations) is not item:
            groups.add(tuple(item['_review_link_keys']))
    for keys in groups:
        hashes = [hashlib.sha256(f'{fingerprint}:{key}'.encode()).hexdigest() for key in keys]
        path_key = hashlib.sha256(f"{catalog_id}:{':'.join(hashes)}".encode()).hexdigest()
        rows = list(conn.execute('''SELECT d.detection_id,d.subject_type,d.identity_id,d.confirmed
            FROM identity_evidence e JOIN clip_detections d USING(detection_id)
            WHERE e.catalog_id=? AND e.detection_key IN ('''+','.join('?' for _ in hashes)+')',
            [catalog_id,*hashes]))
        if len(rows)!=len(keys) or len({r['subject_type'] for r in rows})!=1 or any(r['confirmed'] for r in rows):
            continue
        decided={r['identity_id'] for r in rows if r['identity_id'] is not None}
        if len(decided)>1:
            continue
        if decided:
            from working_identity import accept
            identity_id=next(iter(decided))
            for row in rows:
                accept(conn,row['detection_id'],dict(suggested_identity_id=identity_id,suggestion_tier='probable'))
        conn.executemany('INSERT OR REPLACE INTO identity_path_members VALUES (?,?)',
                         ((r['detection_id'],path_key) for r in rows))


def members(conn, catalog_id, path_key):
    rows=list(conn.execute('''SELECT d.detection_id,d.identity_id,d.confirmed,d.subject_type
        FROM identity_path_members p JOIN clip_detections d USING(detection_id)
        WHERE p.path_key=? AND d.catalog_id=?
        AND NOT EXISTS(SELECT 1 FROM subject_analysis_exclusions x WHERE x.detection_id=d.detection_id)
        ORDER BY d.detection_id''',(path_key,catalog_id)))
    named={(r['subject_type'],r['identity_id']) for r in rows if r['confirmed'] or r['identity_id'] is not None}
    if len(rows)<2 or len(named)>1 or len({r['subject_type'] for r in rows})>1:
        return []
    return [r['detection_id'] for r in rows]


def attach(conn, catalog_id, rows):
    paths={r[0] for r in conn.execute('''SELECT DISTINCT p.path_key
        FROM identity_path_members p JOIN clip_detections d USING(detection_id) WHERE d.catalog_id=?''',(catalog_id,))}
    by_id={r['detection_id']:r for r in rows}
    for path_key in paths:
        ids=members(conn,catalog_id,path_key)
        for did in ids:
            by_id[did].update(path_key=path_key,path_size=len(ids))
