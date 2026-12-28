import os,sys,glob,shutil,json,tempfile,datetime as dt,hashlib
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
# 이전 판 기록이 다른 방으로 적힌 묶음은 빠진 것으로 알리지 않음. 기록에 없는 것만 알림
assert [m[1] for m in core.missing()]==['[시험방 둘] 12.22 17:00 교사차 사진 2장'], core.missing()
st=core.state(); st['done']['20261222_170012345']={'n':1,'files':['a','b'],'room':'시험방 하나','kept':True}; f=open(core.STATE,'w',encoding='utf-8'); json.dump(st,f); f.close()
assert core.missing()==[] and core.back([A,B])==['','']
del st['done']['20261222_170012345']; f=open(core.STATE,'w',encoding='utf-8'); json.dump(st,f); f.close()
class D0(dt.date):
    today=classmethod(lambda c: c(2026,12,24))
real=dt.date; dt.date=D0; assert core.back([A,B])==['','2026-12-22'], core.back([A,B]); dt.date=real
# 한 묶음에서 막혀도 나머지는 정리하고, 만들다 만 파일을 남기지 않음
ph(A,'20261223_140000111',1); ph(A,'20261223_141000111',1)
p_=glob.glob(K+'/'+A+'/대화/*.txt')[0]; f=open(p_,'a',encoding='utf-8',newline=''); f.write('[교사가] [오후 2:00] 사진\r\n[교사가] [오후 2:00] 2-1(5교시) 막히는 과학 수업\r\n[교사나] [오후 2:10] 사진\r\n[교사나] [오후 2:10] 2-2(5교시) 되는 과학 수업\r\n[교사다] [오후 2:30] 사진\r\n'); f.close()
cp=shutil.copyfile
def bad(a,b):
    cp(a,b)
    if '막히는' in b: raise OSError('시험 오류')
shutil.copyfile=bad; core.run(); shutil.copyfile=cp
assert len(core.PROBLEMS)==1 and '막히는' in core.PROBLEMS[0] and core.LAST['up']==1, core.PROBLEMS
assert os.listdir(T+'/12.23 막히는 과학 수업')==[] and len(os.listdir(T+'/12.23 되는 과학 수업'))==1
core.run(); assert not core.PROBLEMS and os.listdir(T+'/12.23 막히는 과학 수업')==['2-1_5교시_막히는 과학 수업_01.jpg']
# 설명 없는 오늘 사진: 예약 실행은 하루 기다리고, 버튼으로는 바로 정할 수 있음
k0=dt.date.today().strftime('%Y%m%d')+'_090000111'; ph(A,k0,1); assert k0 not in [r['key'] for r in core.waiting()] and k0 in [r['key'] for r in core.waiting(True)]
# 받지 못한 동영상의 설명이 같은 사람의 다른 사진에 붙지 않아야 함
C='시험방 셋'; ph(C,'20261223_090500111',1); chat(C,'''--------------- 2026년 12월 23일 수요일 ---------------
[교사가] [오전 9:05] 사진
[교사가] [오후 3:00] 동영상
[교사가] [오후 3:01] 1-2(5교시) 합창 연습 수업 동영상입니다
[교사가] [오후 3:03] 사진 2장
'''); ph(C,'20261223_150300111',2); r_=core.analyse_room(K+'/'+C); assert [x['cap'] for x in r_.values()]==['',''], r_
# 비슷한 활동을 함께 골라 두고 이름을 한 번에 붙임
E_='시험방 넷'; core.CONF['rooms']=[A,B,E_]
for k,c_ in (('090500111',4),('091200111',2),('092000111',6),('094100111',1),('110200111',3),('110500111',2),('141000111',1)): ph(E_,'20261224_'+k,c_)
chat(E_,'''--------------- 2026년 12월 24일 목요일 ---------------
[교사가] [오전 9:05] 사진 4장
[교사가] [오전 9:05] 3학년 합창 발표 준비했어요!!
[교사나] [오전 9:12] 사진 2장
[교사나] [오전 9:12] 3학년 2반 합창 발표 너무 멋졌어요 ^^
[교사가] [오전 9:20] 사진 6장
[교사다] [오전 9:41] 사진
[교사다] [오전 9:41] 3-1 합창 발표 모습이에요~
[교사라] [오전 11:02] 사진 3장
[교사라] [오전 11:02] 급식실에 겨울 장식을 달았어요
[교사라] [오전 11:05] 사진 2장
[교사마] [오후 2:10] 사진
[교사마] [오후 2:10] 우산 찾아가세요. 교무실에 보관 중
''')
day=lambda: [r for r in core.waiting(True) if r['key'][:8]=='20261224']; G=core.similar(day()); print([[r['key'][9:13] for r in g] for g in G])
assert [[r['key'][9:13] for r in g] for g in G]==[['0905','0912','0920','0941'],['1102','1105'],['1410']]
core.decide_many([r['key'] for r in G[0][:3]],'3학년 합창 발표'); assert len(os.listdir(T+'/12.24 3학년 합창 발표'))==12
W=day(); r=next(r for r in W if r['key'][9:13]=='0941'); assert core.guess(r)=='3학년 합창 발표' and core.names_for(W)[0][0]=='3학년 합창 발표', r['cands']     # 앞에서 정한 이름을 미리 채움
assert core.guess(next(r for r in W if r['key'][9:13]=='1102'))==''
core.skip_many([r['key'] for r in W]); assert not day(); core.CONF['rooms']=[A,B]
# 예약 판단
D=dt.datetime; core.CONF.update(time='11:00',days=[0,1,2,3,4])
st=core.state(); st['rooms']={A:'2026-12-24T11:00:30',B:'2026-12-23T11:01:00','_분류':'2026-12-24T11:01:00'}; f=open(core.STATE,'w',encoding='utf-8'); json.dump(st,f); f.close()
assert core.due(D(2026,12,24,10,59))==([],False); assert core.due(D(2026,12,24,11,5))==([B],False); assert core.due(D(2026,12,26,12))==([],False)
import app
G=dict(core.CONF); assert app.check(G,'11','00') is None; assert '서로 다른' in app.check(dict(G,keep=T+'/a'),'11','0'); assert '시각' in app.check(G,'25','0'); assert '드라이브가 아닌' in app.check(dict(G,keep=h+'/G/내 드라이브/x'),'1','0')
print(app.task_script(dict(G)))
print('OK')
