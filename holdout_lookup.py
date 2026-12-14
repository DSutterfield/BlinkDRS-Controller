"""Exact indexed holdout lookup1.0.0,2026-12-14.

The 301-second search range is a candidate superset. The original 300.001-second
ABS predicate remains the authority, including SQLite's timestamp semantics.
"""
LEGACY='''CREATE VIEW evaluation_excluded_clips AS SELECT DISTINCT c.id AS catalog_id FROM clips c JOIN evaluation_holdout_clips h ON CAST(c.blink_media_id AS TEXT)=h.blink_media_id OR (c.device_id=h.device_id AND ABS(julianday(c.captured_at)-julianday(h.captured_at))*86400<=300.001)'''
VIEW='''CREATE VIEW evaluation_excluded_clips AS
 SELECT c.id AS catalog_id FROM evaluation_holdout_clips h JOIN clips c
 ON CAST(c.blink_media_id AS TEXT)=h.blink_media_id
 UNION
 SELECT c.id AS catalog_id FROM evaluation_holdout_clips h JOIN clips c
 ON c.device_id=h.device_id
 AND julianday(c.captured_at) BETWEEN julianday(h.captured_at)-301.0/86400.0 AND julianday(h.captured_at)+301.0/86400.0
 WHERE ABS(julianday(c.captured_at)-julianday(h.captured_at))*86400<=300.001'''
INDEXES=('CREATE INDEX IF NOT EXISTS claim_holdout_media ON clips(CAST(blink_media_id AS TEXT))',
 'CREATE INDEX IF NOT EXISTS claim_holdout_time ON clips(device_id,julianday(captured_at))',
 'CREATE INDEX IF NOT EXISTS claim_type_pool ON subject_type_samples(model_version,subject_type,detection_id DESC) WHERE embedding IS NOT NULL AND quality_score>=.2',
 'CREATE INDEX IF NOT EXISTS claim_exclusion_crop ON subject_analysis_exclusions(crop_sha256)')

def ensure(conn):
 # Schema setup only; callers already initialize the holdout tables/view.
 current=conn.execute("SELECT sql FROM sqlite_master WHERE type='view'AND name='evaluation_excluded_clips'").fetchone()
 if current is None:
  if conn.execute("SELECT 1 FROM sqlite_master WHERE name='evaluation_excluded_clips'").fetchone():return False
  raise RuntimeError('Holdout policy must exist before lookup migration')
 normalize=lambda s:' '.join(s.split()).lower()
 # Preserve any unknown/custom policy verbatim rather than replacing its meaning.
 if normalize(current[0])not in(normalize(LEGACY),normalize(VIEW)):return False
 conn.execute('SAVEPOINT holdout_lookup_v1')
 try:
  for sql in INDEXES:conn.execute(sql)
  if normalize(current[0])!=normalize(VIEW):
   conn.execute('DROP VIEW evaluation_excluded_clips');conn.execute(VIEW)
  conn.execute('RELEASE holdout_lookup_v1')
 except BaseException:
  conn.execute('ROLLBACK TO holdout_lookup_v1');conn.execute('RELEASE holdout_lookup_v1');raise
 return True
