import os,sys,shutil,json,tempfile,datetime as dt,hashlib
h=tempfile.mkdtemp(); os.environ['HOME']=os.environ['USERPROFILE']=h; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','src'))
if sys.stdout: sys.stdout.reconfigure(encoding='utf-8')
# 이전 판 기록
os.makedirs(h+'/KakaoPhoto'); f=open(h+'/KakaoPhoto/state.json','w',encoding='utf-8-sig'); json.dump({'rooms':{'시험방 하나':'2026-12-23T14:38:30','시험방 둘':'2026-12-23T14:38:39','_분류':'2026-12-23T14:38:41'},'done':{'20261223_102555899':{'n':4,'files':['x'],'nas':True,'dir':'Z:\\a\\받은자료\\시험방 하나'},'20261220_125545240':{'n':6,'files':['y'],'nas':True,'dir':''}}},f,ensure_ascii=False); f.close()
f=open(h+'/KakaoPhoto/sort.json','w',encoding='utf-8'); json.dump({'20261223_115832912':{'status':'올림','folder':'12.23 3학년 진로특강','files':['교사라_01.jpg'],'how':'직접 정함'}},f,ensure_ascii=False); f.close()
import core
assert core.import_old() and not core.import_old()
s=core.state(); assert s['done']['20261223_102555899']=={'n':4,'files':['x'],'kept':False,'room':'시험방 하나'}, s
assert s['done']['20261220_125545240']['room']=='시험방 하나'; assert len(core.CONF['rooms'])==2
# 보관 폴더에 가짜 사진과 대화
K=h+'/keep'; T=h+'/G/내 드라이브/사진'; os.makedirs(T); c=dict(core.CONF,keep=K,target=T); core.save_settings(c)
from PIL import Image
n=[0]
def ph(room,key,k):
    d=f'{K}/{room}/사진/{key[:4]}-{key[4:6]}-{key[6:8]}'; os.makedirs(d,exist_ok=True)
    for i in range(k): n[0]+=1; Image.new('RGB',(400,300),(n[0]*7%255,90,120)).save(f'{d}/KakaoTalk_{key}_{i:02d}.jpg')
A,B='시험방 하나','시험방 둘'
for k,c_ in (('20261223_102555899',4),('20261223_102914196',1),('20261223_105943986',2),('20261223_115832912',7),('20261223_120048782',6),('20261223_132018033',3)): ph(A,k,c_)
for k,c_ in (('20261221_101933351',4),('20261221_102122320',1),('20261222_113612056',20),('20261222_115448227',8),('20261222_143908107',6),('20261222_152118336',9)): ph(B,k,c_)
def chat(r,t): os.makedirs(f'{K}/{r}/대화'); f=open(f'{K}/{r}/대화/대화_20261223_143000.txt','w',encoding='utf-8-sig',newline=''); f.write(t.replace('\n','\r\n')); f.close()
chat(A,'''--------------- 2026년 12월 23일 수요일 ---------------
[교사가 (별명)] [오전 10:14] 오늘 34교시 진로특강은 강당에서 합니다.
[교사나 선생님] [오전 10:25] 사진 4장
[교사나 선생님] [오전 10:26] 1-6(2교시) 우리 동네 이야기 수업
[교사다 선생님] [오전 10:29] 사진
[교사다 선생님] [오전 10:29] 1-5(1교시) 세계 문화 이해 수업
[교사다 선생님] [오전 10:59] 사진 2장
[교사다 선생님] [오전 11:00] 1-3(3교시) 우리 동네 이야기 수업
[교사라] [오전 11:58] 사진 7장
[교사다 선생님] [오후 12:00] 사진 6장
[교사다 선생님] [오후 12:01] 1-2(4교시) 세계 문화 이해 수업
[교사마 선생님] [오후 1:20] 사진 3장
[교사마 선생님] [오후 1:20] 1-4(3교시) 세계 문화 이해 수업
''')
chat(B,'''--------------- 2026년 12월 21일 월요일 ---------------
[교사바] [오전 10:19] 사진 4장
[교사바] [오전 10:19] 3-1함께 만드는 수업 호신술 수업입니다
[교사사] [오전 10:21] 사진
[교사사] [오전 10:21] 교무실에 보관 중입니다. 
--------------- 2026년 12월 22일 화요일 ---------------
[교사바] [오전 11:36] 사진 20장
[교사바] [오전 11:36] 3학년5반 도시 탐구 함께 만드는 수업 사진입니다
[교사아] [오전 11:54] 사진 8장
[교사아] [오전 11:56] 저희 반도 열심히 만들었어요 
[교사자 선생님] [오후 2:39] 사진 6장
[교사차] [오후 3:21] 사진 9장
[교사차] [오후 5:00] 사진 2장
''')
miss=core.run(); print('빠진 사진',miss); core.mark_sorted()
tree={d:len(os.listdir(T+'/'+d)) for d in sorted(os.listdir(T))}; print(tree)
assert tree=={'12.21 함께 만드는 수업 호신술 수업':4,'12.22 도시 탐구 함께 만드는 수업':20,'12.23 세계 문화 이해 수업':10,'12.23 우리 동네 이야기 수업':6}
core.run(); assert tree=={d:len(os.listdir(T+'/'+d)) for d in sorted(os.listdir(T))}
F={d:sorted(os.listdir(T+'/'+d)) for d in os.listdir(T)}; print(F['12.23 세계 문화 이해 수업'])
assert F['12.23 우리 동네 이야기 수업']==['1-3_3교시_우리 동네 이야기 수업_01.jpg','1-3_3교시_우리 동네 이야기 수업_02.jpg']+['1-6_2교시_우리 동네 이야기 수업_%02d.jpg'%i for i in range(1,5)]
assert not [f for v in F.values() for f in v if '교사' in f]; assert core.load()['20261223_102555899']['who']=='교사나'
W=core.waiting(); print([(r['key'],core.person(r['who']),core.guess(r)) for r in W]); assert len(W)==4
core.decide('20261222_143908107','함께 만드는 수업'); core.decide('20261222_152118336','함께 만드는 수업'); D_=sorted(os.listdir(T+'/12.22 함께 만드는 수업')); assert D_==['함께 만드는 수업_%02d.jpg'%i for i in range(1,16)],D_; core.skip('20261221_102122320'); assert len(core.waiting())==1
# 예약 판단
D=dt.datetime; core.CONF.update(time='11:00',days=[0,1,2,3,4])
st=core.state(); st['rooms']={A:'2026-12-24T11:00:30',B:'2026-12-23T11:01:00','_분류':'2026-12-24T11:01:00'}; f=open(core.STATE,'w',encoding='utf-8'); json.dump(st,f); f.close()
assert core.due(D(2026,12,24,10,59))==([],False); assert core.due(D(2026,12,24,11,5))==([B],False); assert core.due(D(2026,12,26,12))==([],False)
import app
G=dict(core.CONF); assert app.check(G,'11','00') is None; assert '서로 다른' in app.check(dict(G,keep=T+'/a'),'11','0'); assert '시각' in app.check(G,'25','0'); assert '드라이브가 아닌' in app.check(dict(G,keep=h+'/G/내 드라이브/x'),'1','0')
print(app.task_script(dict(G)))
print('OK')
