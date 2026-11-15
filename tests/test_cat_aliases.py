import copy
import json
import os
import pickle
import unittest
from pathlib import Path
from unittest.mock import patch

from cat_fragment_alias import annotate, components, supported
from review_path_policy import compatible


class AliasGateUnitTests(unittest.TestCase):
    def edge(self):
        evidence = dict(inside=30, fraction=1., spread=[40., 60.], delta=[0., 0.])
        return dict(left=0, right=1, gap_seconds=1., evidence=[evidence, evidence])

    def test_supported_bidirectional_edge_connects(self):
        owners, accepted = components([0, 1], [self.edge()])
        self.assertEqual(owners, {0: 0, 1: 0})
        self.assertEqual(len(accepted), 1)

    def test_fork_or_join_requires_more_evidence(self):
        edge = self.edge()
        for extra in (dict(edge, left=2), dict(edge, right=2)):
            owners, accepted = components([0, 1, 2], [edge, extra])
            self.assertEqual(accepted, [])

    def test_one_endpoint_is_not_sufficient(self):
        edge = self.edge()
        edge['evidence'] = [edge['evidence'][0], dict(inside=0)]
        self.assertFalse(supported(edge))

    def test_weak_spread_and_long_gap_are_not_accepted(self):
        edge = self.edge()
        self.assertFalse(supported(dict(edge, gap_seconds=3.)))
        edge['evidence'] = [dict(edge['evidence'][0], spread=[1., 2.])]*2
        self.assertFalse(supported(edge))


class CatAliasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import cv2
        cv2.setNumThreads(1)
        cls.root = Path(os.environ.get('BLINK_ALIAS_FIXTURE_ROOT', Path(__file__).resolve().parents[2]))
        if not (cls.root.parent/'cat-shadow/34308-fresh.pkl').exists():
            raise unittest.SkipTest('Set BLINK_ALIAS_FIXTURE_ROOT to the offline 34308 fixture directory')
        cls.tracks = pickle.loads((cls.root.parent/'cat-shadow/34308-fresh.pkl').read_bytes())
        data = json.loads((cls.root.parent/'motion-34308/dense-proposals.json').read_text())
        cls.env = patch.dict(os.environ, BLINK_CAT_FRAGMENT_ALIASES='1')
        cls.env.start()
        cls.out, cls.audit = annotate(cls.root.parent/'cats-dogs/clips/34308.mp4', cls.tracks, data, cv2)
        cls.cats = [t for t in cls.out if t['subject_type'] == 'Cat']

    @classmethod
    def tearDownClass(cls):
        cls.env.stop()

    def test_actual_cat_aliases_preserve_times_views_and_dog(self):
        self.assertTrue(compatible(self.cats))
        self.assertEqual(self.out[0], self.tracks[0])
        for a, b in zip(self.tracks, self.out):
            for key in ('first_seen_seconds', 'last_seen_seconds', 'crop_jpeg', 'views'):
                self.assertEqual(a.get(key), b.get(key))

    def test_no_certificate_cannot_relax_positive_overlap(self):
        self.assertFalse(compatible([{k: v for k, v in t.items() if k != '_cat_alias_certificate'} for t in self.cats]))

    def test_metadata_dictionary_cannot_forge_local_certificate(self):
        self.assertFalse(compatible([dict(t, _cat_alias_certificate=dict(valid=True)) for t in self.cats]))

    def test_changed_time_crop_or_box_invalidates_certificate(self):
        for change in ({'last_seen_seconds': 99.}, {'crop_jpeg': b'changed'}, {'first_box': [1, 2, 3, 4]}):
            changed = [dict(t) for t in self.cats]
            changed[0].update(change)
            self.assertFalse(compatible(changed))

    def test_dog_insertion_or_substitution_refused(self):
        self.assertFalse(compatible(self.cats + [self.out[0]]))
        changed = [dict(t) for t in self.cats]
        changed[0]['subject_type'] = 'Dog'
        self.assertFalse(compatible(changed))

    def test_group_subset_cannot_reuse_original_certificate(self):
        self.assertFalse(compatible(self.cats[:2]))

    def test_human_confirmation_or_exclusion_blocks_alias_reuse(self):
        for change in ({'confirmed': True}, {'analysis_excluded': True}, {'identity_id': 99}):
            changed = [dict(t) for t in self.cats]
            changed[0].update(change)
            self.assertFalse(compatible(changed))

    def test_alias_flag_off_refuses_certificate(self):
        with patch.dict(os.environ, BLINK_CAT_FRAGMENT_ALIASES='0'):
            self.assertFalse(compatible(self.cats))

    def test_serialized_certificate_is_not_a_wire_capability(self):
        self.assertFalse(compatible(pickle.loads(pickle.dumps(self.cats))))
        from pc_helper_wire import validate_review_links
        with self.assertRaises(ValueError):
            validate_review_links(self.out)

    def test_certificate_is_bound_to_video_fingerprint(self):
        from cat_fragment_alias import bound
        self.assertTrue(bound(self.cats[0], self.audit['video_sha256']))
        self.assertFalse(bound(self.cats[0], 'different-video'))

    def test_ambiguous_routes_return_original_tracks_without_decoding(self):
        from types import SimpleNamespace
        with patch('cat_vector_tracker.follow', return_value=([], {'reservations': [1]})):
            output, audit = annotate('unused', self.tracks, {}, SimpleNamespace())
        self.assertIs(output, self.tracks)
        self.assertIn('abstained', audit)

    def test_gap_evidence_missing_or_weak_or_reverse_inconsistent_refused(self):
        edge = self.audit['edges'][0]
        for change in ({'inside': 0}, {'fraction': .5}, {'spread': [2, 3]}, {'delta': [100, 100]}):
            modified = copy.deepcopy(edge)
            modified['evidence'][1].update(change)
            self.assertFalse(supported(modified))
        self.assertFalse(supported(dict(edge, gap_seconds=2.26)))

    def test_competing_predecessor_or_successor_abstains(self):
        edge = self.audit['edges'][0]
        for duplicate in (dict(edge, right=7), dict(edge, left=7)):
            _, accepted = components(range(8), [edge, duplicate])
            self.assertEqual(accepted, [])


if __name__ == '__main__':
    unittest.main()
