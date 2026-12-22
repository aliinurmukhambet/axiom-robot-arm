import os,sys,time,math
from pathlib import Path
root=Path(__file__).resolve().parent
os.environ['MPLCONFIGDIR']=str(root/'mpl')
import cv2 as cv
import mediapipe as mp
import numpy as np
V=mp.tasks.vision
def decode(p,w,h,closed):
    def dist(i,j):return math.hypot((p[i].x-p[j].x)*w,(p[i].y-p[j].y)*h)
    span=max(1,dist(5,17))
    fist=sum(dist(i,0)<dist(i-2,0)*1.07 for i in [8,12,16,20])>=3
    pinch=dist(4,8)/span
    mode='pause' if fist else ('close' if pinch<(.53 if closed else .33) else 'open')
    def clip(v):return min(1.,max(0.,v))
    return mode,clip((p[9].x-.20)/.60),clip((.72-p[9].y)/.50)
def options():
    return V.HandLandmarkerOptions(base_options=mp.tasks.BaseOptions(model_asset_path=str(root/'hand.task')),running_mode=V.RunningMode.VIDEO,num_hands=1,min_hand_detection_confidence=.35,min_hand_presence_confidence=.36,min_tracking_confidence=.30)

class Finder:
    def __init__(self):
        self.cx=320;self.cy=180;self.misses=0
        opt=options()
        opt.running_mode=V.RunningMode.IMAGE
        self.zoom=V.HandLandmarker.create_from_options(opt)
    def __call__(self,hand,img,now):
        rgb=cv.cvtColor(img,cv.COLOR_BGR2RGB)
        raw=hand.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB,data=rgb),now)
        if raw.hand_landmarks:p=raw.hand_landmarks[0]
        else:
            side=288
            centers=[(self.cx,self.cy),(320,180),(168,180),(472,180)]
            cx,cy=centers[self.misses%4]
            x=max(0,min(640-side,int(cx-side/2)))
            y=max(0,min(360-side,int(cy-side/2)))
            crop=np.ascontiguousarray(rgb[y:y+side,x:x+side])
            raw=self.zoom.detect(mp.Image(image_format=mp.ImageFormat.SRGB,data=crop))
            if not raw.hand_landmarks:
                self.misses+=1
                return None
            p=raw.hand_landmarks[0]
            for a in p:a.x=(x+a.x*side)/640;a.y=(y+a.y*side)/360
        if len(p)!=21 or not all(math.isfinite(a.x) and math.isfinite(a.y) for a in p):return None
        self.cx=p[9].x*640;self.cy=p[9].y*360;self.misses=0
        return p
def main():
    test='--test' in sys.argv
    opts=options()
    track=Finder()
    with V.HandLandmarker.create_from_options(opts) as hand:
        if test:
            img=np.zeros((360,640,3),np.uint8)
            assert not hand.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB,data=img),1).hand_landmarks
            print('MODEL_OK',cv.__version__,mp.__version__);return
        demo='--simulate' in sys.argv
        class Synthetic:
            def isOpened(self):return True
            def read(self):
                time.sleep(.032)
                if counter in (0,1,12,13,14):return False,None
                return True,np.zeros((360,640,3),np.uint8)
            def release(self):pass
        cap=Synthetic() if demo else cv.VideoCapture(0,cv.CAP_AVFOUNDATION)
        if not cap.isOpened():cap.release();sys.exit(11)
        title='AXIOM | One hand   -   Esc to stop'
        closed=False;last=0;parent=os.getppid()
        os.set_blocking(1,False)
        counter=-1;bad=0;hidden=0;seen=False;invalid=0
        try:
            while os.getppid()==parent:
                counter+=1
                if demo and counter>110:sys.exit(24)
                try:ok,img=cap.read()
                except cv.error:ok=False
                if not ok or img is None or not img.size:
                    bad+=1
                    if bad>90:sys.exit(12)
                    time.sleep(.04)
                    continue
                bad=0
                height,width=img.shape[:2]
                k=min(640/width,360/height)
                img=cv.flip(cv.warpAffine(img,np.float32([[k,0,(640-width*k)/2],[0,k,(360-height*k)/2]]),(640,360)),1)
                now=max(last+1,int(time.monotonic()*1000));last=now
                tracked=track(hand,img,now)
                mode,x,y='lost',0.,0.
                if demo or tracked:
                    if demo:
                        from types import SimpleNamespace
                        p=[SimpleNamespace(x=.40+(i%4)*.04+.08*math.sin(counter*.1),y=.8-i*.03) for i in range(21)]
                    else:p=tracked
                    if len(p)!=21 or not all(math.isfinite(a.x) and math.isfinite(a.y) for a in p):continue
                    mode,x,y=decode(p,640,360,closed)
                    if mode!='pause':closed=mode=='close'
                    pts=[(int(v.x*640),int(v.y*360)) for v in p]
                    for chain in [[0,1,2,3,4],[0,5,6,7,8],[5,9,10,11,12],[9,13,14,15,16],[13,17,18,19,20],[17,0]]:
                        for i,j in zip(chain,chain[1:]):cv.line(img,pts[i],pts[j],(240,220,30),2)
                    for pt in pts:cv.circle(img,pt,4,(40,145,255),-1)
                    cv.circle(img,pts[9],11,(255,255,255),2)
                try:os.write(1,f"{mode} {x} {y} {time.monotonic()}\n".encode())
                except BlockingIOError:pass
                cv.rectangle(img,(128,79),(512,259),(200,180,80),1)
                status=mode.upper() if mode!='lost' else ('HOLD' if track.misses<5 else 'SHOW PALM - MOVE CLOSER')
                cv.putText(img,status+'   |   ESC to stop',(15,32),cv.FONT_HERSHEY_SIMPLEX,.65,(245,245,245),2)
                cv.imshow(title,img)
                key=cv.waitKey(1)
                if key==27:sys.exit(21)
                visible=cv.getWindowProperty(title,cv.WND_PROP_VISIBLE)
                if visible>0:seen=True
                if seen and visible==0:sys.exit(22)
                if not seen and counter>100 and visible==0:sys.exit(23)
        finally:cap.release();cv.destroyAllWindows()
if __name__=='__main__':
    try:main()
    except Exception as e:
        import traceback
        print('fault',type(e).__name__,traceback.extract_tb(e.__traceback__)[-1].lineno,flush=True)
        sys.exit(15)


