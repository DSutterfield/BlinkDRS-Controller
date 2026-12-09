Exact validation-frame cache qualification and pilot, 2026-12-09

This experiment qualifies controller 1.2.138's bounded frame reuse on Pi while
Dell continues using three workers. Private and production inference retain one
Torch/OpenCV/proposal thread on Pi, and Dell's existing one-thread worker policy.

The operator-owned Pi pc-helper config selects validation_frame_cache_mb=0 or128
(integer only). The default is0; packet data cannot enable caching. Enabling128
only reuses exact BGR source frames during authoritative Dell-result replay.
It does not alter detector proposals, evidence, frame selection/order, optical
flow, crop validation, identity/reference guards, scoring, thresholds or results.
All publication fences remain intact. Worker/model/protocol versions are unchanged.

The cache has a separate ContextVar and attempt lifetime from the existing64MiB
helper endpoint cache. It stores immutable bytes and retains a suffix of candidate
indices within128MiB of pixel storage, checks source/renderer identity and geometry,
verifies complete source/renderer hashes before successful replay exit, and clears
owned frames on success, failure or cancellation. Nested/helper scopes allocate
no additional validation cache. Other threads cannot read or mutate its storage.
Cache setup/copy/index/hit allocation failures disable caching and continue the
native decoder; native validation errors retain their original fail-closed behavior.
The128MiB bound describes owned pixels, not the entire Python/decoder/model process.
Existing1536MiB cgroup memory protection and zero swap remain in effect.

Tests cover byte limits, suffix/backward reads, duplicates, oversize/unwanted
frames, exact noncontiguous pixel copies, read-only hits, source and renderer
replacement, full hash checks with restored timestamps, geometry/FPS/prefix
binding, unrelated readers, cleanup, cancellation/bounds even on hits, closed
readers, nested/helper/thread isolation, four allocation-pressure paths, sparse
reader position semantics, trusted-config/default-off behavior and fail-soft
optional diagnostics. Existing route, association, source/crop and publication
fence regressions are included. Windows-only transport cache-scope tests also run.

The30-minute production control precedes private Pi computation. Five serialized
private cases use CPUQuota100%,MemoryMax1536MiB,swap0,Nice19,IOWeight1 and controller,
host reserve, memory, temperature, recording/Live View guards. The three Water
Bowl outputs are compared with the earlier frozen authoritative baseline's
canonical observations and prepared scoring. The30-second42069 case compares
a fresh cache-off/on pair; its private route budget is240s to finish qualification.
Production route budget stays180s. Original immutable fixture equivalence checks
(source bytes, pinned reference rows/policy, full reference and own-clip contexts)
remain mandatory; only the private manifest's frozen reference-file SHA is adapted.
Private runs cannot publish or update the live catalog.

Deployment pauses new claims and waits for current leases and controller activity
to drain. Pi and Dell sources/pins are backed up and paired, with cache initially
off. Only idle controller and standby services restart; identity and SMB stay up.
Dell monitor remains installed and restarts its idle helper after config toggling.
Three freshly ready worker models must report Torch1/OpenCV1 before claims resume.
No lease reset, forced requeue, packet deletion or completed-work discard occurs.

The30-minute live pilot uses the same sampler as control. A separate guard can
set cache0 for subsequent attempts if controller probes, host reserve, per-job
memory/OOM or cache audit checks fail. It never kills or resets an analysis.
Optional per-token cache diagnostics contain counts/resources, not pixels/features.
Accepted clips are counted by authoritative accepted_at timestamps, then joined
with Dell RPC and cache records. Replayed-but-unaccepted work is not throughput.
Slow jobs above10/12minutes are listed with Pi service/gate/end-to-end timing.
Short live windows and different clip mixes limit throughput conclusions.

Private media, retained packets/manifests, references, model assets and machine
configuration remain excluded from Git. Raw private evidence remains under:
 /home/dan/BlinkDVR/.deployment-checks/frame-cache-pilot-20261209
The archived qualification/pilot programs are fixed to this authorized location.
Do not overwrite run IDs or reuse them with another catalog/reference context.
RESULTS.txt and results.json record observed results, limitations and evidence hashes.
