"""Migrate supported subject Types without discarding historical evidence."""
import re

SUBJECT_TYPES = ('Person', 'Cat', 'Dog', 'Unknown')
_CHECK = re.compile(r"CHECK\s*\(\s*subject_type\s+IN\s*\(([^)]+)\)\s*\)", re.I)
_TABLE = re.compile(r'CREATE\s+TABLE\s+(?:"clip_detections"|\[clip_detections\]|`clip_detections`|clip_detections)(?=\s*\()', re.I)


def ensure_subject_types(conn):
    row = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='clip_detections'").fetchone()
    if row is None:
        return
    match = _CHECK.search(row[0])
    if match is None:
        raise RuntimeError('Unexpected subject schema; Type migration was not applied.')
    if tuple(re.findall(r"'([^']+)'", match[1])) == SUBJECT_TYPES:
        return
    if conn.in_transaction:
        raise RuntimeError('Subject Type migration must precede catalog transactions.')
    foreign_keys = conn.execute('PRAGMA foreign_keys').fetchone()[0]
    conn.execute('PRAGMA foreign_keys=OFF')
    try:
        conn.execute('BEGIN IMMEDIATE')
        # Another catalog connection may have completed this while we waited.
        sql = conn.execute("SELECT sql FROM sqlite_master WHERE name='clip_detections'").fetchone()[0]
        match = _CHECK.search(sql)
        if match is None:
            raise RuntimeError('Unexpected subject schema; Type migration was not applied.')
        if tuple(re.findall(r"'([^']+)'", match[1])) == SUBJECT_TYPES:
            conn.commit()
            return
        # SQLite validates triggers/views on other tables during ALTER TABLE.
        # Preserve and temporarily remove those dependencies within this same
        # transaction; leaving them live between DROP/RENAME invalidates ALTER.
        definitions = conn.execute("""SELECT type,name,sql FROM sqlite_master WHERE sql IS NOT NULL
            AND (type IN ('trigger','view') OR (type='index' AND tbl_name='clip_detections'))
            ORDER BY CASE type WHEN 'index' THEN 0 WHEN 'view' THEN 1 ELSE 2 END,name""").fetchall()
        conn.execute('''CREATE TABLE IF NOT EXISTS retired_subject_types (
            source_table TEXT NOT NULL, detection_id INTEGER NOT NULL,
            original_type TEXT NOT NULL, retired_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY(source_table,detection_id))''')
        allowed = ','.join("'" + kind + "'" for kind in SUBJECT_TYPES)
        for table in ('clip_detections', 'identity_evidence', 'subject_type_samples'):
            if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
                conn.execute(f'''INSERT OR IGNORE INTO retired_subject_types(source_table,detection_id,original_type)
                    SELECT ?,detection_id,subject_type FROM {table} WHERE subject_type NOT IN ({allowed})''', (table,))
        replacement = _TABLE.sub('CREATE TABLE clip_detections_types_new', sql, count=1)
        replacement = _CHECK.sub(f'CHECK(subject_type IN ({allowed}))', replacement, count=1)
        conn.execute(replacement)
        columns = [r[1] for r in conn.execute('PRAGMA table_info(clip_detections)')]
        quoted = lambda column: '"' + column.replace('"', '""') + '"'
        fields = ','.join(quoted(c) for c in columns)
        values = ','.join(f"CASE WHEN subject_type IN ({allowed}) THEN subject_type ELSE 'Unknown' END" if c == 'subject_type' else quoted(c) for c in columns)
        conn.execute(f'INSERT INTO clip_detections_types_new({fields}) SELECT {values} FROM clip_detections')
        for kind, name, _ in definitions:
            if kind in ('trigger', 'view'):
                quoted_name = '"' + name.replace('"', '""') + '"'
                conn.execute(f'DROP {kind.upper()} {quoted_name}')
        conn.execute('DROP TABLE clip_detections')
        conn.execute('ALTER TABLE clip_detections_types_new RENAME TO clip_detections')
        # Normalize historical metadata before reinstating learning vetoes.
        # This changes no embeddings or eligibility and cannot teach a reference.
        for table in ('identity_evidence', 'subject_type_samples'):
            if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
                conn.execute(f"UPDATE {table} SET subject_type='Unknown' WHERE subject_type NOT IN ({allowed})")
        for _, _, definition in definitions:
            conn.execute(definition)
        # Notify existing catalog clients through the preserved normal triggers.
        conn.execute("""UPDATE clip_detections SET subject_type=subject_type WHERE detection_id IN
            (SELECT detection_id FROM retired_subject_types WHERE source_table='clip_detections')""")
        if conn.execute('PRAGMA foreign_key_check').fetchone():
            raise RuntimeError('Subject Type migration failed link validation.')
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.execute(f'PRAGMA foreign_keys={foreign_keys}')
