# Type recognition checkpoint: Clip 37746

November 22, 2026: controller 1.2.109 is installed on the configured Pi, with matching inference source and pins in the PC helper. The fresh Pi baseline returned 6 Dog / 1 Cat / 1 Unknown; the tested Type correction returned 8 Cat / 0 Dog / 0 Unknown, including when optional broad search was forced to time out. All eight are Levi (Cat), per Dan; named identification was not evaluated or tuned.

Person detection and original Person resolution behavior are preserved. Individual identification requirements, crops, identity features and model assets were not changed. Human-confirmed records and the target recording were preserved. Seven held-out clips, 25 background images, and 163 distinct checks across Pi and Windows were verified.

Next investigation: gray Cat views in Water Bowl Clip 37408, approximately 8.68–15.00 seconds, still turn into Dog. Investigate Type reference confusion and later processing before doing more individual identification work. Distant Cat 37416 and remaining climbing Cat 37254 misses remain open. Retain 37746 and both Dog controls as hold-out regressions. The broader context experiment did not resolve 37408 and was excluded from the release.

Full evidence and source snapshot:
C:/Users/DanSu/Documents/Codex/2026-10-14/g/outputs/Levi37746/Investigation-37746.md
C:/Users/DanSu/Documents/Codex/2026-10-14/g/outputs/Levi37746/controller-source-1.2.109.zip

The authoritative source tested here was captured from the installed Pi 1.2.108, then updated to 1.2.109. This local checkout was 1.2.104 and remains behind the installed production source. Existing pc_helper_queue.py and untracked tests/test_pi_first.py work was left intact. Reconcile with the production snapshot before a later commit or deployment. No commit or push was made for this investigation.
