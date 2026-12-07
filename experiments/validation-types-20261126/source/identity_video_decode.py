"""Read exact sampled source frames, recovering failed seeks sequentially."""
import logging


class SampledFrameReader:
    def __new__(cls,path,cv2,checkpoint=None):
        from portable_video import enabled,Reader
        return Reader(path,cv2,checkpoint) if enabled() else super().__new__(cls)
    def __init__(self,path,cv2,checkpoint=None):
        self.path=str(path)
        self.cv2=cv2
        self.checkpoint=checkpoint
        self.capture=cv2.VideoCapture(self.path)
        self.next_index=None

    def read(self,index):
        if self.next_index is None:
            self.capture.set(self.cv2.CAP_PROP_POS_FRAMES,index)
            ok,frame=self.capture.read()
            if ok and frame is not None:return frame
            logging.warning('Sample seek failed at frame %s; retrying source sequentially: %s',index,self.path)
            self.capture.release()
            self.capture=self.cv2.VideoCapture(self.path)
            self.next_index=0
        if index<self.next_index:
            raise ValueError('Sequential recovery requires increasing sample indices.')
        while self.next_index<=index:
            if self.checkpoint and self.next_index%32==0:self.checkpoint()
            ok,frame=self.capture.read()
            if not ok or frame is None:
                raise ValueError('A sampled video frame could not be decoded after sequential retry '
                                 f'(target {index}, stopped at {self.next_index}).')
            self.next_index+=1
        return frame

    def close(self):
        self.capture.release()

class ExactFrameReader:
    """Use sequential decoding for evidence compared across nearby frames.

    Some MP4s open successfully at an indexed seek but return different pixels.
    Reopen for a backward request instead of using the time-based seek.
    """
    def __new__(cls,path,cv2,checkpoint=None):
        from portable_video import enabled,Reader
        return Reader(path,cv2,checkpoint) if enabled() else super().__new__(cls)
    def __init__(self,path,cv2,checkpoint=None):
        self.path=str(path)
        self.cv2=cv2
        self.checkpoint=checkpoint
        self.capture=cv2.VideoCapture(self.path)
        self.next_index=0

    def read(self,index):
        if index<self.next_index:
            self.capture.release()
            self.capture=self.cv2.VideoCapture(self.path)
            self.next_index=0
        while self.next_index<index:
            if self.checkpoint and self.next_index%16==0:
                self.checkpoint()
            if not self.capture.grab():
                raise ValueError('Could not reach the requested source frame.')
            self.next_index+=1
        ok,pixels=self.capture.read()
        if not ok or pixels is None:
            raise ValueError('Could not decode the requested source frame.')
        self.next_index+=1
        return pixels

    def close(self):
        self.capture.release()
