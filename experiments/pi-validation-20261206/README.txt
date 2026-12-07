Pi validation optimization candidate, December 6, 2026

Isolated source: source/
Focused patch against the installed171-file pin set: candidate.patch
Original five changed files, fingerprint verified: originals/
New file: replay_frame_cache.py
Regression tests: tests/ (38 passed locally and on Pi)

Private validation settings used:
BLINK_AI_THREADS=1; BLINK_AI_CV_THREADS=1; BLINK_PROPOSAL_THREADS=1
BLINK_ROUTE_FRAME_CACHE_MB=64
BLINK_ROUTE_MOTION_CACHE_MB=512
BLINK_ROUTE_LAZY_MOTION_SPILL=1
BLINK_PI_REPLAY_FRAME_CACHE=1
RGB cache:256MiB RAM +1GiB temporary spill, per replay only.

These were isolated controller-side replay tests. No production installation,
source pins, protocol, live catalog, recognition models or settings were changed.
Do not apply the512MiB motion cache to Pi inference without a model-loaded
memory test. Runtime process-tree1536MiB and system512MiB reserve guards remain
required. Existing180second route-association budget was not increased.

Deployment would need coordinated source inventory/version updates (the new
module changes171 to172 source files), helper pin rollout, a production backup,
and controller idle checks before any restart. The working development checkout
contains unrelated changes; apply the focused changes rather than replacing it.

Patch preserves each existing file's line-ending style. Its Python statements
match tested source. git apply --check passed against the pinned originals.
