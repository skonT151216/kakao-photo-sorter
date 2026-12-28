"""사진 이름 정하기 창: 비슷한 묶음이 미리 골라지고, 이름 한 번으로 모두 정리되는지. (자료는 모두 지어낸 것)"""
import os,sys,tempfile
if sys.stdout: sys.stdout.reconfigure(encoding='utf-8')
h=tempfile.mkdtemp(); os.environ['HOME']=os.environ['USERPROFILE']=h; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','src'))
import core,app
from PIL import Image,ImageGrab
K=h+'/keep';T=h+'/t';os.makedirs(T);A='시험방 하나';core.save_settings(dict(core.CONF,rooms=[A],keep=K,target=T,auto=False))
L=[('20261224','목'),('20261226','토')];n=0
D={'20261224':[(9,5,'교사가',4,'3학년 합창 발표 공연 준비했어요!!'),(9,12,'교사나',2,'3학년 2반 합창 발표 너무 멋졌어요 ^^'),(9,20,'교사가',6,''),(9,41,'교사다',1,'3-1 합창 발표 연주 모습입니다~'),(11,2,'교사라',3,'급식실에 겨울 장식을 달았어요'),(11,5,'교사라',2,''),(14,10,'교사마',1,'우산 찾아가세요. 교무실에 보관 중')],'20261226':[(10,0,'교사바',3,'')]}
txt=[]
for d,_ in L:
    txt.append(f'--------------- {d[:4]}년 {int(d[4:6])}월 {int(d[6:])}일 요일 ---------------')
    for hh,mm,who,c,cap in D[d]:
        k=f'{d}_{hh:02d}{mm:02d}00111';p=f'{K}/{A}/사진/{d[:4]}-{d[4:6]}-{d[6:]}';os.makedirs(p,exist_ok=True)
        for i in range(c): n+=1; Image.new('RGB',(400,300),(n*37%200+40,n*71%200+40,150)).save(f'{p}/KakaoTalk_{k}_{i:02d}.jpg')
        tm='[%s %d:%02d]'%('오전' if hh<12 else '오후',hh if hh<=12 else hh-12,mm)
        txt.append(f'[{who}] {tm} 사진'+(f' {c}장' if c>1 else ''))
        if cap: txt.append(f'[{who}] {tm} {cap}')
os.makedirs(f'{K}/{A}/대화');open(f'{K}/{A}/대화/대화_20261228_1.txt','w',encoding='utf-8-sig').write('\n'.join(txt))
print([[r['key'][9:13] for r in g] for g in core.similar([r for r in core.waiting(True) if r['key'][:8]=='20261224'])])
w=app.root(); w.geometry("200x100+0+0"); w.update()
S=lambda n: os.environ.get('SHOT') and (w.update(), ImageGrab.grab(**({} if os.name=='nt' else dict(xdisplay=os.environ['DISPLAY']))).save(f'names_{n}.png'))
top=lambda: [c for c in w.winfo_children() if c.winfo_class()=='Toplevel'][0]
def a(): S('n1'); u=top().ui; u['var'].set('3학년 합창 발표'); w.after(300,b)
def b(): S('n2'); top().ui['ok'](); w.after(4000,c)
def c(): S('n3'); print({d:sorted(os.listdir(T+'/'+d)) for d in os.listdir(T)}); u=top().ui; u['var'].set('겨울 장식'); u['ok'](); w.after(4000,d)
def d(): S('n4'); got={x:len(os.listdir(T+'/'+x)) for x in os.listdir(T)}; ok=got=={'12.24 3학년 합창 발표':13,'12.24 겨울 장식':5} and [r['key'][9:13] for r in core.waiting(True)]==['1410','1000']; print(got,'OK' if ok else '실패',flush=True); os._exit(0 if ok else 1)
w.after(1500,a); app.name_window(w)
