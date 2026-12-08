-- BlinkDRS catalog I/O index profile 1.0.0, updated 2026-12-08.
-- Tested against a consistent private catalog; no recognition/data changes.
-- Apply only through the guarded deployment procedure after a fresh backup.
CREATE INDEX catalog_confirmed_unassigned_lookup
ON clip_detections(subject_type,identity_id,detection_id,catalog_id)
WHERE confirmed=1 AND identity_id IS NULL;
