import unittest

from animal_review_routes import bracketed_fragments, short_gap


def trajectory(start, stop, position, step):
    return {
        frame: {'box': [x, 100, x + 150, 300]}
        for frame in range(start, stop + 1)
        for x in [position + (frame - start) * step]
    }


class RouteHandoffTests(unittest.TestCase):
    def test_overlapping_footprints_with_continuing_motion_bridge_brief_loss(self):
        earlier = trajectory(0, 9, 200, -3)
        later = trajectory(18, 28, 146, -3)
        self.assertTrue(short_gap(earlier, later, 30))

    def test_disagreement_or_missing_motion_leaves_fragments_separate(self):
        earlier = trajectory(0, 9, 200, -3)
        for later in (
            trajectory(18, 28, 146, 3),
            trajectory(18, 28, 146, 0),
            trajectory(25, 35, 146, -3),
            trajectory(18, 28, 350, -3),
        ):
            with self.subTest(later=later):
                self.assertFalse(short_gap(earlier, later, 30))

    def test_loose_crop_needs_saved_views_on_both_sides_and_no_competitor(self):
        model = 'dinov2-small-cls-v1:test'

        def crop(key, start, stop, vector, views=()):
            return dict(key=key, crop_seconds=start, first_seen_seconds=start,
                        last_seen_seconds=stop, embedding=vector,
                        embedding_model=model, views=list(views))

        def view(seconds, vector):
            return dict(seconds=seconds, embedding=vector, embedding_model=model)

        early = crop('early', 0, 1, [0, 1], [view(1, [1, 0])])
        loose = crop('loose', 2, 2, [1, 0])
        late = crop('late', 3, 4, [1, 0])
        competing = crop('competing', 0, 4, [0, 1], [view(1, [0, 1]), view(3, [0, 1])])
        tracks = [early, loose, late, competing]
        owners = {'early': 0, 'loose': 1, 'late': 0, 'competing': 2}
        evidence = lambda track: {0: 20, 2: 10} if track is loose else {}
        self.assertEqual(bracketed_fragments(tracks, owners, evidence)['loose']['component'], 0)
        self.assertEqual(bracketed_fragments([early, loose, competing], owners, evidence), {})
        competing['views'][1] = view(3, [1, 0])
        self.assertEqual(bracketed_fragments(tracks, owners, evidence), {})
