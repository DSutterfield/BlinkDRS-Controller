Pi validation queue investigation, diagnostic 1.0.0, December 10, 2026

Read Notes/Pi-Validation-Queue-2026-12-10.txt before reuse. This is a private
operator diagnostic, not a production runtime or an automatic benchmark.
Production source, settings, leases, accepted results and media are unchanged.

validation_case.py --selftest checks native cProfile imports without analysis.
Never name a script profile.py: it shadows the stdlib profiling dependency.
The fixture must be operator-staged under Pi .deployment-checks with immutable
original packets/manifests/videos and a full private scoring catalog. Raw
fixtures are deliberately excluded from Git. Preserve all human rows. Only
unconfirmed own-clip derived rows without identity samples are removed from
the PRIVATE snapshot. Compact Type references are exported separately.

The coordinator pauses only new claims, drains every current lease, checks
idle priority, then runs the two private validators sequentially. Use a unit
with CPUQuota100%, MemoryMax1536M, swap0, Nice19, IOWeight1, RuntimeMax36min.
Pi standby also honors this claims-paused marker. Keep Dell's three models
loaded and unchanged. No private result is submitted or published to live DB.

Run observer.py independently with CPU20%/128M/swap0 and guard.py with10%/64M.
The observer checks controller health, Live View and recording priority and
host reserve every4s, then owns a75s watchdog heartbeat. Slow synchronous
SQLite checks must not own that heartbeat. On expiry the guard stops ONLY the
private unit before releasing ONLY its exact owned pause. Bound all units and
keep independent cleanup available. The coordinator finally releases its own
pause; final-check.py requires normal claims, accepted packet hashes, unchanged
175-file Pi inventory and healthy services. Provide the matching operator
pi-source-hashes.json from the December9 runtime inventory before final check.

cProfile times include instrumentation and cache effects. Nested cumulative
times overlap. BufferedReader.read includes waiting on the exact FFmpeg pipe;
it is not a measurement of disk stalls or SQLite contention. Unit memory
includes file cache and both parent/child; process RSS is reported separately.
Do not use the intentionally paused investigation window as a throughput test.

Historical diagnostic attempts: snapshot heartbeat timeout safely resumed
claims; then a misnamed profiler failed import before replay. Both were
corrected, preserved in private operator evidence, and excluded from live
analysis failures. The successful pair passed native source-bound replay and
read-only preparation. No production optimization is deployed by this report.
