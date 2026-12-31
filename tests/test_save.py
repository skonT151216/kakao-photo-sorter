"""가짜 카카오톡으로 저장부터 정리까지 전체 과정"""
import os, sys, json, subprocess, time, tempfile, shutil
sys.stdout.reconfigure(encoding='utf-8')
h = tempfile.mkdtemp(); real = os.environ['USERPROFILE']; os.environ['USERPROFILE'] = h
docs = subprocess.run(['powershell', '-NoProfile', '-Command', "[Environment]::GetFolderPath('MyDocuments')"], capture_output=True, text=True).stdout.strip(); print('문서 폴더', docs)
os.environ['USERPROFILE'] = real
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src')); import core, app
app.HERE = os.path.dirname(os.path.abspath(app.__file__)); fake = os.path.abspath(sys.argv[1]); shutil.rmtree(core.HOME, ignore_errors=True); os.makedirs(core.HOME)
T = os.path.join(h, 'target'); os.makedirs(T); core.save_settings(dict(core.DEFAULT, rooms=['시험방 하나'], keep=os.path.join(h, 'keep'), target=T))
P, G, V = 'ChatroomDrawerContentsPhotoDelegate', 'ChatroomDrawerContentsImagesDelegate', 'ChatroomDrawerContentsVideoDelegate'
D, E = '2026. 12. 23', '2026. 12. 22'
def ph(k, n): return ['KakaoTalk_%s_%02d.jpg' % (k, i) for i in range(n)]
items = [
  dict(day=D, label='KakaoTalk_20261223_150000123.mp4, 동영상', cls=V, files=['KakaoTalk_20261223_150000123.mp4']),
  dict(day=D, label='KakaoTalk_20261223_102555899_00.jpg, 사진 4장', cls=G, files=ph('20261223_102555899', 4)),
  dict(day=D, label='late', after='KakaoTalk_20261223_091000111_00.jpg', cls=P, files=ph('20261223_091000111', 1)),
  dict(day=D, label='late', after='KakaoTalk_20261223_090500111_00.jpg', cls=P, files=ph('20261223_090500111', 1)),
  dict(day=E, label='', cls=V, files=['교실 영상.mp4']), dict(day=E, label='', cls=V, files=['행사 영상.mp4']),
  dict(day=E, label='KakaoTalk_20261222_113612056_00.jpg, 사진 2장', cls=G, files=ph('20261222_113612056', 2)),
] + [dict(day='2026. 12. 1', label='KakaoTalk_20261201_1000%05d_00.jpg' % i, cls=P, files=ph('20261201_1000%05d' % i, 1)) for i in range(12)]
chat = '''--------------- 2026년 12월 22일 화요일 ---------------
[교사가] [오전 9:00] 동영상
[교사가] [오전 9:01] 3-1(1교시) 과학 탐구 수업 영상입니다
[교사나] [오전 11:36] 사진 2장
[교사나] [오전 11:36] 3-5 도시 탐구 수업 사진입니다
[교사다] [오후 2:00] 동영상
--------------- 2026년 12월 23일 수요일 ---------------
[교사가] [오전 9:05] 사진
[교사나] [오전 9:10] 사진
[교사다] [오전 10:25] 사진 4장
[교사다] [오전 10:26] 1-6(2교시) 우리 동네 이야기 수업
[교사가] [오후 3:00] 동영상
[교사가] [오후 3:01] 1-2(5교시) 합창 연습 수업 동영상입니다
'''
def go(items, label, fails=False, room='시험방 하나', text='', tint=90):
    j = os.path.join(h, 'a.json'); json.dump(dict(chat=text or chat, items=items, room=room, tint=tint), open(j, 'w', encoding='utf-8'), ensure_ascii=False)
    p = subprocess.Popen([fake, j]); time.sleep(6); t = time.time()
    try: r = app.collect([room], '2026-12-22')
    finally:
        p.kill(); p.wait(); time.sleep(1)
    log = open(os.path.join(os.environ['TEMP'], 'fake.log'), encoding='utf-8').read()
    print('== %s %.0f초' % (label, time.time() - t), r); print(open(core.LOGF(), encoding='utf-8').read()[-3500:] if hasattr(core, 'LOGF') else ''); print(log[-1200:]); assert 'FORBIDDEN' not in log
    assert bool(r) == fails, r; return r, [int(x.split()[1]) for x in log.splitlines() if x.startswith('saved ')]
def tree(): return {d: sorted(os.listdir(os.path.join(T, d))) for d in sorted(os.listdir(T))}
import glob; core.LOGF = lambda: sorted(glob.glob(os.path.join(core.HOME, 'log_*.txt')))[-1]
r, n = go(items, '첫 실행'); print(json.dumps(tree(), ensure_ascii=False, indent=1)); assert n == [1, 2, 3, 6, 0, 4, 5], n      # 사진 먼저, 그다음 동영상
assert tree() == {'12.22 도시 탐구 수업': ['3-5_도시 탐구 수업_01.jpg', '3-5_도시 탐구 수업_02.jpg'], '12.23 우리 동네 이야기 수업': ['1-6_2교시_우리 동네 이야기 수업_%02d.jpg' % i for i in range(1, 5)], '12.23 합창 연습 수업': ['1-2_5교시_합창 연습 수업_01.mp4']}
W = core.waiting(); print([(x['key'], core.amount(x['files']), x['t'], x['cap']) for x in W]); assert sum(core.is_video(x['files'][0]) for x in W) == 2      # 시각을 모르는 동영상 둘은 짝을 단정하지 않고 물음
# 카카오톡을 껐다 켜서 이름이 사라진 사진(2, 3)은 다시 받아도 되지만 정리 결과는 그대로여야 함
b = tree(); w = len(core.waiting()); r, n = go(items, '다시 실행'); assert set(n) <= {2, 3} and tree() == b and len(core.waiting()) == w, n
new = dict(day=E, label='', cls=V, files=['새 영상.mp4']); chat = chat.replace('[교사다] [오후 2:00] 동영상', '[교사다] [오후 2:00] 동영상\n[교사다] [오후 2:30] 동영상'); r, n = go(items[:4] + [new] + items[4:], '이름 없는 동영상 하나 추가'); assert 4 in n and set(n) <= {2, 3, 4} and len(core.waiting()) == w + 1, n
b = tree(); core.CONF['video'] = False; r, n = go([dict(day=D, label='KakaoTalk_20261223_160000123.mp4, 동영상', cls=V, files=['KakaoTalk_20261223_160000123.mp4'])] + items, '동영상 끔'); assert set(n) <= {3, 4} and tree() == b, n
# 받은 폴더에 이미 있어서 새 파일이 생기지 않는 사진: 실패로 보지 않음
core.CONF['video'] = True; core.save_settings(dict(core.CONF)); recv = os.path.join(docs, '카카오톡 받은 파일')
if not os.path.isdir(recv): recv = os.path.join(real, 'Documents', '카카오톡 받은 파일')
k = '20261223_170000111'; from PIL import Image; Image.new('RGB', (50, 50), '#123456').save(os.path.join(recv, 'KakaoTalk_%s_00.jpg' % k))
r, n = go([dict(day=D, label='late', after='KakaoTalk_%s_00.jpg' % k, cls=P, files=ph(k, 1), nofile=True)] + items, '새 파일이 생기지 않음'); assert k in core.state()['done'] and core.state()['rooms'].get('시험방 하나')
# 저장이 끝나지 않는 동영상이 맨 앞에 있어도 뒤의 사진은 받아서 정리하고, 세 번 안 되면 넘어감
os.environ['KPS_IDLE'] = '6'; hang = dict(day=D, label='KakaoTalk_20261223_180000123.mp4, 동영상', cls=V, files=['KakaoTalk_20261223_180000123.mp4'], hang=True)
one = dict(day=D, label='KakaoTalk_20261223_173000123_00.jpg', cls=P, files=ph('20261223_173000123', 1)); chat += '[교사나] [오후 5:30] 사진\n[교사나] [오후 5:30] 2-1(6교시) 별자리 관찰 수업\n'
r, n = go([hang, one] + items, '끝나지 않는 동영상 1', True); assert 1 in n and '12.23 별자리 관찰 수업' in tree(), (n, tree())
go([hang, one] + items, '끝나지 않는 동영상 2', True); go([hang, one] + items, '끝나지 않는 동영상 3'); assert core.state()['fail']['20261223_180000123@시험방 하나'] == 3
b = open(os.path.join(os.environ['TEMP'], 'fake.log'), encoding='utf-8').read(); go([hang, one] + items, '넘어간 뒤'); assert 'hang' not in open(os.path.join(os.environ['TEMP'], 'fake.log'), encoding='utf-8').read()
# 다른 방에 묶음 번호가 같고 내용이 다른 사진: 둘째 방도 따로 받아 보관하고, 새 파일이 없으면 받은 것으로 치지 않음
B2, k2 = '시험방 둘', '20261222_113612056'; core.save_settings(dict(core.CONF, rooms=['시험방 하나', B2])); t2 = '--------------- 2026년 12월 22일 화요일 ---------------\n[교사마] [오전 11:36] 사진 2장\n[교사마] [오전 11:36] 2-2(4교시) 지도 그리기 수업\n'
I2 = lambda **k: [dict(day=E, label='KakaoTalk_%s_00.jpg, 사진 2장' % k2, cls=G, files=ph(k2, 2), **k)]; own = lambda: {k: v for k, v in core.state()['done'].items() if v['room'] == B2}
sums = lambda room: sorted(core.md5(f) for f in glob.glob(os.path.join(core.roomdir(room), '사진', '2026-12-22', 'KakaoTalk_%s_*' % k2))); one1 = sums('시험방 하나'); assert len(one1) == 2
go(I2(nofile=True), '둘째 방, 새 파일 없음', True, B2, t2, 200); assert not own() and not sums(B2) and B2 not in core.state()['rooms']
go(I2(), '둘째 방, 번호가 같고 내용이 다름', False, B2, t2, 200); assert len(own()) == 1 and len(sums(B2)) == 2 and not set(sums(B2)) & set(one1) and sums('시험방 하나') == one1 and len(tree()['12.22 지도 그리기 수업']) == 2, (own(), tree())
print('OK')
