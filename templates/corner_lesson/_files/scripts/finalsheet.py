"""two frames of every clip from ../final.mp4 -> qc/final_1..3.jpg"""
import acd,subprocess,edit; from PIL import Image,ImageDraw; from concurrent.futures import ThreadPoolExecutor
T=[(i,a+f*(b-a)) for i,a,b in edit.SHOTS for f in (.25,.8)]
def g(j):
    o=subprocess.run(["ffmpeg","-v","error","-ss",f"{j[1]:.3f}","-i","../final.mp4","-frames:v","1","-vf","scale=270:480","-f","rawvideo","-pix_fmt","rgb24","-"],capture_output=True).stdout
    im=Image.frombytes("RGB",(270,480),o); ImageDraw.Draw(im).text((4,4),f"{j[0]} {j[1]:.1f}",fill="yellow",font_size=18); return im
I=list(ThreadPoolExecutor(6).map(g,T)); n=30
for k in range(0,len(I),n):
    s=Image.new("RGB",(2700,1440)); [s.paste(x,(q%10*270,q//10*480)) for q,x in enumerate(I[k:k+n])]; s.save(f"qc/final_{k//n+1}.jpg",quality=90)
