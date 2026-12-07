"""Local review decisions, independent of Blink's viewed metadata."""
import sqlite3
from contextlib import closing

def ensure(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS clip_reviews (catalog_id INTEGER PRIMARY KEY REFERENCES clips(id) ON DELETE CASCADE, reviewed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, source TEXT NOT NULL)")
    conn.execute("CREATE TRIGGER IF NOT EXISTS clear_clip_review_after_delete AFTER DELETE ON clips BEGIN DELETE FROM clip_reviews WHERE catalog_id=OLD.id; END")
    conn.execute("CREATE TABLE IF NOT EXISTS clip_review_migrations (version INTEGER PRIMARY KEY)")
    if conn.execute('SELECT 1 FROM clip_review_migrations WHERE version=1').fetchone():return
    tables={r[0]for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not {'clip_detections','clip_unknown_motion'}<=tables:return
    # One-time preservation of complete human decisions; never infer from watched.
    conn.execute("""INSERT OR IGNORE INTO clip_reviews(catalog_id,source)
        SELECT c.id,'completed-human-review-migration' FROM clips c WHERE
        EXISTS(SELECT 1 FROM clip_unknown_motion m WHERE m.catalog_id=c.id)
        OR (EXISTS(SELECT 1 FROM clip_detections d WHERE d.catalog_id=c.id)
            AND NOT EXISTS(SELECT 1 FROM clip_detections d WHERE d.catalog_id=c.id AND d.confirmed<>1))""")
    conn.execute('INSERT INTO clip_review_migrations VALUES(1)')

def mark(db_path,catalog_id):
    with closing(sqlite3.connect(db_path))as conn,conn:
        ensure(conn)
        if not conn.execute('SELECT 1 FROM clips WHERE id=? AND local_present=1',(catalog_id,)).fetchone():raise LookupError('Locally available clip not found')
        previous=conn.execute('SELECT 1 FROM clip_reviews WHERE catalog_id=?',(catalog_id,)).fetchone()is not None
        conn.execute("INSERT OR IGNORE INTO clip_reviews(catalog_id,source) VALUES(?,'explicit-clip-review')",(catalog_id,))
        return previous


def complete_identity_review(conn,catalog_id):
    """Called only after a human review action, never automatic ID scoring."""
    ensure(conn)
    rows=conn.execute('SELECT confirmed FROM clip_detections WHERE catalog_id=?',(catalog_id,)).fetchall()
    empty_confirmed=conn.execute('SELECT 1 FROM clip_unknown_motion WHERE catalog_id=?',(catalog_id,)).fetchone()
    if empty_confirmed or rows and all(r[0]for r in rows):
        conn.execute("INSERT OR IGNORE INTO clip_reviews(catalog_id,source)VALUES(?,'completed-human-identity-review')",(catalog_id,))
        return True
    return False
