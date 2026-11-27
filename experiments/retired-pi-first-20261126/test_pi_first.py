import unittest
from unittest.mock import patch

from identity_analysis import claim_job, queue_clip, set_worker_status
from pc_helper_queue import transaction
import test_pc_helper_queue


class PiFirstTests(unittest.TestCase):
    setUp = test_pc_helper_queue.HelperQueueTests.setUp

    def queue_overflow(self):
        queue_clip(self.db, 2)
        with transaction(self.db) as conn:
            conn.execute("UPDATE identity_analysis_jobs SET updated_at='2026-10-01' WHERE catalog_id=1")

    def test_healthy_pi_gets_the_next_clip_and_helper_can_take_overflow(self):
        with patch.dict('os.environ', BLINK_PI_FIRST='1', BLINK_PC_ROUTE_HELPER_ONLY='0'):
            set_worker_status(self.db, 'ready', 'Ready')
            self.assertIsNone(self.q.claim('PC-slot-1', 'contract'))
            self.queue_overflow()
            self.assertEqual(self.q.claim('PC-slot-1', 'contract')['catalog_id'], 2)
            self.assertEqual(claim_job(self.db)['catalog_id'], 1)

    def test_stale_worker_does_not_hold_clips(self):
        with patch.dict('os.environ', BLINK_PI_FIRST='1', BLINK_PC_ROUTE_HELPER_ONLY='0'):
            set_worker_status(self.db, 'analyzing', 'Analyzing')
            with transaction(self.db) as conn:
                conn.execute("UPDATE identity_worker_status SET updated_at=datetime('now','-2 minutes')")
            self.assertEqual(self.q.claim('PC-slot-1', 'contract')['catalog_id'], 1)

    def test_helper_only_mode_overrides_pi_preference(self):
        with patch.dict('os.environ', BLINK_PI_FIRST='1', BLINK_PC_ROUTE_HELPER_ONLY='1'):
            set_worker_status(self.db, 'ready', 'Ready')
            self.assertEqual(self.q.claim('PC-slot-1', 'contract')['catalog_id'], 1)

    def test_reservation_is_rechecked_before_leasing(self):
        with patch.dict('os.environ', BLINK_PI_FIRST='1', BLINK_PC_ROUTE_HELPER_ONLY='0'):
            set_worker_status(self.db, 'ready', 'Ready')
            self.queue_overflow()
            first = True

            def controller_ready():
                nonlocal first
                if not first:
                    self.assertEqual(claim_job(self.db)['catalog_id'], 1)
                first = False
                return True

            self.q.ready = controller_ready
            self.assertIsNone(self.q.claim('PC-slot-1', 'contract'))
            self.assertEqual(claim_job(self.db)['catalog_id'], 2)
