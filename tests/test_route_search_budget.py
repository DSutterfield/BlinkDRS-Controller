import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
import numpy as np
from animal_route_runtime import collect


class SearchBudgetTests(unittest.TestCase):
    def setup_reader(self):
        cv=SimpleNamespace(CAP_PROP_FPS=1,CAP_PROP_FRAME_COUNT=2)
        reader=SimpleNamespace(capture=SimpleNamespace(get=lambda key:{1:4.,2:4}[key]),
                               read=Mock(return_value=np.zeros((64,64,3),dtype=np.uint8)),close=Mock())
        models=SimpleNamespace(cv2=cv,proposal_detector=SimpleNamespace(detect=Mock(return_value=[])))
        return reader,models

    def test_background_search_can_continue_past_old_limit_but_remains_bounded(self):
        reader,models=self.setup_reader()
        with patch('identity_video_decode.ExactFrameReader',return_value=reader), \
                patch('animal_route_runtime.time.monotonic',side_effect=[0.,241.,901.]):
            with self.assertRaisesRegex(TimeoutError,'search budget reached'):
                collect('isolated',[],models,lambda jpeg:{})
        reader.read.assert_called_once_with(0)
        reader.close.assert_called_once()

    def test_cancellation_still_stops_the_longer_search_immediately(self):
        reader,models=self.setup_reader();cancel=Mock(side_effect=RuntimeError('test cancellation'))
        with patch('identity_video_decode.ExactFrameReader',return_value=reader):
            with self.assertRaisesRegex(RuntimeError,'test cancellation'):
                collect('isolated',[],models,lambda jpeg:{},checkpoint=cancel)
        reader.read.assert_not_called();reader.close.assert_called_once()


if __name__=='__main__':unittest.main()
