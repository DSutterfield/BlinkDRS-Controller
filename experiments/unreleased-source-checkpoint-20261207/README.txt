Unreleased development source checkpoint — December 7, 2026

These files preserve the working development variants that differed from the
verified Pi1.2.136 runtime. They are NOT a release and must not replace the
deployed controller tree. The manifest records exact original bytes and the
deployed counterpart when one exists. The files are overlays, not a complete
standalone runtime. Private inference/control gates remain outstanding for the
broader recognition recovery work; see Notes/RecoveryThreeCats-2026-11-29.md.
The active repository root is aligned with the captured, tested production
runtime. This archive prevents unfinished recovery from being mislabeled as
deployed merely because all work is now committed. No live service is changed.

Some captured files were already equal to deployed source; consult the per-file
differs_from_deployed/deployed_sha256 metadata rather than the folder name.
The association forwarding regression belongs to the deployed frame-store
change and is retained in the active tests as well as this historical snapshot.
