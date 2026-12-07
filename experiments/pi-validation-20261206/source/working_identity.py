"""Terminal model decisions. Human confirmations remain a separate state."""

def ensure(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS identity_working (
        detection_id INTEGER PRIMARY KEY REFERENCES clip_detections ON DELETE CASCADE,
        identity_id INTEGER NOT NULL REFERENCES identities ON DELETE CASCADE)""")
    conn.execute("""CREATE TRIGGER IF NOT EXISTS working_identity_label_change
        AFTER UPDATE OF identity_id,subject_type,confirmed ON clip_detections
        WHEN NEW.confirmed=1 OR NEW.identity_id IS NOT OLD.identity_id OR NEW.subject_type<>OLD.subject_type
        BEGIN DELETE FROM identity_working WHERE detection_id=NEW.detection_id; END""")


def resolved_sql(alias='d'):
    from dog_review_config import enabled
    pilot_guard = (f" AND ({alias}.subject_type<>'Dog' OR EXISTS(SELECT 1 FROM identity_working w "
                   f"WHERE w.detection_id={alias}.detection_id AND w.identity_id={alias}.identity_id))") if enabled() else ""
    return (f"({alias}.identity_id IS NOT NULL{pilot_guard} AND EXISTS(SELECT 1 FROM identities wi "
            f"WHERE wi.identity_id={alias}.identity_id AND wi.active=1 AND wi.subject_type={alias}.subject_type))")


def resolved(conn, did):
    return conn.execute(f'SELECT 1 FROM clip_detections d WHERE d.detection_id=? AND {resolved_sql()}', (did,)).fetchone() is not None


def accept(conn, did, proposal):
    if not proposal or proposal.get('suggestion_tier') != 'probable':
        return False
    iid = proposal.get('suggested_identity_id')
    if not _accept_one(conn,did,iid):
        return False
    path = conn.execute("""SELECT d.catalog_id,p.path_key FROM clip_detections d
        JOIN identity_path_members p USING(detection_id) WHERE d.detection_id=?""",(did,)).fetchone()
    if path:
        from identity_paths import members
        for member in members(conn,path['catalog_id'],path['path_key']):
            if member!=did:
                _accept_one(conn,member,iid)
    return True


def _accept_one(conn,did,iid):
    changed = conn.execute(f"""UPDATE clip_detections AS d SET identity_id=?
        WHERE detection_id=? AND confirmed=0 AND NOT {resolved_sql()}
        AND EXISTS(SELECT 1 FROM identities i WHERE i.identity_id=? AND i.active=1 AND i.subject_type=d.subject_type)
        AND NOT EXISTS(SELECT 1 FROM subject_analysis_exclusions x WHERE x.detection_id=d.detection_id)
        AND NOT EXISTS(SELECT 1 FROM clip_unknown_motion n WHERE n.catalog_id=d.catalog_id)""", (iid,did,iid))
    if not changed.rowcount:
        return False
    conn.execute('INSERT OR REPLACE INTO identity_working VALUES (?,?)', (did,iid))
    conn.execute('DELETE FROM dog_review_requests WHERE detection_id=?', (did,))
    return True
