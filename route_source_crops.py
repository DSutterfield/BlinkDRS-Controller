"""Retain final original-source JPEG crops instead of full-resolution frames."""
class SourceCrops:
    def __init__(self,cv2):
        self.cv2=cv2;self.saved={};self.bytes=0
    def remember(self,index,image,proposals):
        for proposal in proposals:
            a,b,c,d=map(round,proposal['box']);key=(index,a,b,c,d)
            h,w=image.shape[:2]
            if not 0<=a<c<=w or not 0<=b<d<=h:raise ValueError('Source crop escapes original frame')
            if key in self.saved:continue
            ok,jpeg=self.cv2.imencode('.jpg',image[b:d,a:c],[self.cv2.IMWRITE_JPEG_QUALITY,85])
            if ok:self.saved[key]=jpeg;self.bytes+=jpeg.nbytes
    def jpeg(self,index,box):
        return self.saved.get((index,*map(round,box)))
