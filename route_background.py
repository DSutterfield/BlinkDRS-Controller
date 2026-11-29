"""Conservative clip-local background screening; original evidence is unchanged."""
import numpy as np

class Background:
    def __init__(self,video,tracks,cv2,checkpoint):
        from identity_video_decode import ExactFrameReader
        self.cv2=cv2;reader=ExactFrameReader(video,cv2,checkpoint)
        self.frames={}
        try:
            self.fps=reader.capture.get(cv2.CAP_PROP_FPS)
            count=int(reader.capture.get(cv2.CAP_PROP_FRAME_COUNT))
            uniform=set(range(0,count,max(1,round(self.fps*.5))))
            anchors={round(t['crop_seconds']*self.fps)for t in tracks if 'crop_seconds'in t}
            from portable_video import plan_frames
            plan_frames(reader,sorted(uniform|anchors))
            for at in sorted(uniform|anchors):
                checkpoint();self.frames[at]=self.gray(reader.read_view(at))
            self.median=np.median(np.stack([self.frames[at]for at in sorted(uniform)]),axis=0).astype(np.uint8)
        finally:reader.close()
    def gray(self,image):
        return self.cv2.cvtColor(self.cv2.resize(image,(image.shape[1]//2,image.shape[0]//2),interpolation=self.cv2.INTER_LINEAR_EXACT),self.cv2.COLOR_BGR2GRAY)
    def stats(self,gray,box):
        a,b,c,d=[round(x/2)for x in box]
        residual=self.cv2.absdiff(gray,self.median)[max(0,b):d,max(0,a):c]
        if not residual.size:return dict(fraction=1.,mean=255.,p95=255.)
        return dict(fraction=float(np.mean(residual>20)),mean=float(np.mean(residual)),p95=float(np.percentile(residual,95)))
    def changed(self,gray,window):
        x,y,w,h=window;s=self.stats(gray,[x,y,x+w,y+h])
        return s['fraction']>=.01 or s['mean']>=3
    def screen(self,tracks,proposals,background_rejected=lambda t:False):
        from cat_vector_tracker import coverage
        kept=[];rejected=[]
        for t in tracks:
            protected=(t.get('subject_type') not in ('Unknown','Cat','Dog') or t.get('confirmed')or t.get('analysis_excluded')or t.get('identity_id')is not None
                       or t.get('subject_type')in ('Cat','Dog') and not background_rejected(t))
            if protected or 'review_crop_box'not in t:kept.append(t);continue
            stats=self.stats(self.frames[round(t['crop_seconds']*self.fps)],t['review_crop_box'])
            corroborated=any(r['confidence']>=.25 and r['subject_type']in('Cat','Dog')
                             and (t['subject_type']=='Unknown' or r.get('frame')is not None and abs(r['frame']/self.fps-t['crop_seconds'])>=.2)
                             and min(coverage(r['box'],t['review_crop_box']),coverage(t['review_crop_box'],r['box']))>=.4 for r in proposals)
            if not corroborated and stats['fraction']<.01 and stats['mean']<3 and stats['p95']<=8:
                rejected.append(dict(key=t['key'],reason='unchanged background; no independent animal box',**stats))
            else:kept.append(t)
        return kept,rejected
