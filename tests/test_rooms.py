"""엔진의 저장·보관 흐름을 두 방으로 확인: 묶음 번호가 같고 내용이 다른 사진, 새로 받은 파일이 없는 방, 실패 뒤 다시 받기.
카카오톡 화면만 가짜이고(engine_run.ps1) 기록·보관·정리는 실제 코드. 자료는 모두 지어낸 것"""
import os, sys, io, glob, json, base64, hashlib, shutil, subprocess, tempfile, unittest, datetime as dt
if sys.stdout: sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.abspath(os.environ.get('KPS_SRC') or os.path.join(HERE, '..', 'src')); sys.path.insert(0, SRC)
HOME = tempfile.mkdtemp(); os.environ['HOME'] = os.environ['USERPROFILE'] = HOME      # 실제 설정과 기록은 건드리지 않음
import core
from PIL import Image
A, B = '시험방 하나', '시험방 둘'; DAY, K = '2026-12-24', '20261224_090000111'
def jpg(c): b = io.BytesIO(); Image.new('RGB', (60, 40), c).save(b, 'JPEG'); return b.getvalue()
sha = lambda b: hashlib.sha256(b).hexdigest()
RED, BLUE, GREEN = jpg('#c03020'), jpg('#2040c0'), jpg('#20a040')
def item(key, *data, **k):
    names = ['KakaoTalk_%s_%02d.jpg' % (key, i) for i in range(len(data))]; return dict(dict(key=key, day=k.pop('day', DAY), n=max(1, len(data)), files=[dict(name=n, data=base64.b64encode(d).decode()) for n, d in zip(names, data)]), **k)
def chat(who, *x, day=DAY): y, m, d = day.split('-'); return '\r\n'.join(['--------------- %s년 %d월 %d일 목요일 ---------------' % (y, int(m), int(d))] + ['[%s] [오전 9:00] %s' % (who, i) for i in x])

class Rooms(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.recv, self.keep, self.t = (os.path.join(self.d, x) for x in ('recv', 'keep', 'target')); os.makedirs(self.t)
        for f in glob.glob(os.path.join(core.HOME, '*')): os.remove(f)
        core.save_settings(dict(core.DEFAULT, rooms=[A, B], keep=self.keep, target=self.t, auto=False))
    def run_engine(self, a, b, since=DAY, back='', closed=(), rooms=(A, B)):
        w = os.path.join(self.d, 'world.json')
        with open(w, 'w', encoding='utf-8') as f: json.dump(dict(closed=list(closed), rooms={A: a, B: b}), f, ensure_ascii=False)
        p = subprocess.run(['powershell' if os.name == 'nt' else 'pwsh', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', os.path.join(HERE, 'engine_run.ps1'), '-Engine', os.path.join(SRC, 'engine.ps1'), '-Recv', self.recv, '-Data', w, '-Rooms', '|'.join(rooms), '-Keep', self.keep] + (['-Since', since] if since else []) + (['-Back', back] if back else []),
                           capture_output=True, encoding='utf-8', errors='replace'); self.out = p.stdout + p.stderr
        self.assertNotIn('ParserError', self.out); self.saved = [l[5:] for l in p.stdout.splitlines() if l.startswith('SAVE ')]; return p.returncode
    def kept(self, room): return [sha(open(f, 'rb').read()) for f in sorted(glob.glob(os.path.join(self.keep, room, '사진', '*', 'KakaoTalk_*')))]
    def done(self, room): return {k: v for k, v in core.state()['done'].items() if v['room'] == room}
    def test_번호가_같고_내용이_다른_두_방(self):
        a, b = dict(chat=chat('교사가', '사진', '1-1(1교시) 과학 탐구 수업'), items=[item(K, RED)]), dict(chat=chat('교사나', '사진'), items=[item(K, BLUE)])
        self.assertEqual(self.run_engine(a, b), 0, self.out); self.assertEqual(self.saved, [A + ' 0', B + ' 0'], self.out)
        self.assertEqual((self.kept(A), self.kept(B)), ([sha(RED)], [sha(BLUE)]), self.out); self.assertEqual((len(self.done(A)), len(self.done(B))), (1, 1)); self.assertTrue(all(v['kept'] for v in core.state()['done'].values()))
        self.assertNotEqual(*[list(self.done(r).values())[0]['files'] for r in (A, B)])
        core.run(); core.mark_sorted(); W = core.waiting(True); self.assertEqual([r['room'] for r in W], [B]); core.decide(W[0]['key'], '합창'); self.assertEqual(core.missing(), [])
        self.assertEqual(sorted(sha(open(f, 'rb').read()) for f in glob.glob(self.t + '/*/*')), sorted([sha(RED), sha(BLUE)]))
        s = core.state()['done']; self.assertEqual(self.run_engine(a, b), 0, self.out); self.assertEqual((self.saved, core.state()['done']), ([], s))      # 다시 실행해도 그대로
        self.assertEqual(self.run_engine(a, b, rooms=(B, A)), 0, self.out); self.assertEqual((self.saved, core.state()['done']), ([], s))
    def test_둘째_방에_새로_받은_파일이_없으면_받은_것이_아님(self):
        a, b = dict(chat=chat('교사가', '사진'), items=[item(K, RED)]), dict(chat=chat('교사나', '사진'), items=[item(K, nofile=True)])
        for x in (b, dict(b, items=[item('', nofile=True)]), dict(b, items=[item('', nofile=True, after=K)])):
            self.setUp(); self.assertEqual(self.run_engine(a, x), 2, self.out); self.assertEqual((len(self.done(A)), self.done(B), self.kept(B)), (1, {}, []), self.out); self.assertNotIn(B, core.state()['rooms']); self.assertIn(A, core.state()['rooms'])
            self.assertEqual([m[2] for m in core.missing()], [B])
            self.assertEqual(self.run_engine(a, dict(b, items=[item(K, BLUE)])), 0, self.out); self.assertEqual(self.kept(B), [sha(BLUE)])      # 다음에 받아지면 그때 등록
    def test_이름_없는_사진도_방마다(self):
        a, b = dict(chat=chat('교사가', '사진'), items=[item(K, RED)]), dict(chat=chat('교사나', '사진'), items=[dict(item(K, BLUE), key='', after=K)])
        self.assertEqual(self.run_engine(a, b), 0, self.out); self.assertEqual((self.kept(A), self.kept(B)), ([sha(RED)], [sha(BLUE)]), self.out)
    def test_첫째_방에서_받다_만_파일을_둘째_방이_쓰지_않음(self):
        a, b = dict(chat=chat('교사가', '사진'), items=[item(K, RED, stuck=True)]), dict(chat=chat('교사나', '사진'), items=[item(K, BLUE)])
        self.assertEqual(self.run_engine(a, b), 2, self.out); self.assertEqual(self.kept(B), [sha(BLUE)], self.out); self.assertEqual(self.done(A), {})
        self.assertEqual(self.run_engine(dict(a, items=[item(K, RED)]), b), 0, self.out); self.assertEqual((self.kept(A), self.kept(B)), ([sha(RED)], [sha(BLUE)]), self.out)
    def test_실패_횟수는_방마다(self):
        a, b = dict(chat=chat('교사가', '사진'), items=[item(K, stuck=True)]), dict(chat=chat('교사나', '사진'), items=[item(K, BLUE)])
        for i in (2, 2, 0): self.assertEqual(self.run_engine(a, b, rooms=(A,)), i, self.out)
        self.assertEqual(self.run_engine(a, b), 0, self.out); self.assertEqual(self.kept(B), [sha(BLUE)], self.out); self.assertEqual(self.saved, [B + ' 0'])
    def test_1_3_0_실패_기록을_이어_셈(self):
        with open(core.STATE, 'w', encoding='utf-8') as f: json.dump(dict(rooms={}, done={}, fail={K: 3}), f)
        a = dict(chat=chat('교사가', '사진'), items=[item(K, stuck=True)]); self.assertEqual(self.run_engine(a, a, rooms=(A,)), 0, self.out); self.assertEqual(self.saved, [])
    def test_이어받은_기록의_방이_틀려도_다시_받지_않음(self):
        for kept in (False, True):
            self.setUp()
            with open(core.STATE, 'w', encoding='utf-8') as f: json.dump(dict(rooms={}, done={K: dict(n=1, files=['없는파일'], kept=kept, room=B)}), f)
            a = dict(chat=chat('교사가', '사진'), items=[item(K, RED)]); self.assertEqual(self.run_engine(a, a, rooms=(A,)), 0, self.out); self.assertEqual((self.saved, core.missing()), ([], []), self.out)
    def test_실패한_뒤_다시_받음(self):
        two = dict(chat=chat('교사가', '사진 2장'), items=[item(K, RED, GREEN)]); a = dict(two, items=[item(K, stuck=True)]); b = dict(chat=chat('교사나'), items=[item('20261224_080000111', BLUE)])
        self.assertEqual(self.run_engine(a, b), 2, self.out); self.assertEqual((self.kept(A), len(self.kept(B))), ([], 1)); self.assertEqual(self.run_engine(two, b), 0, self.out); self.assertEqual(self.kept(A), [sha(RED), sha(GREEN)]); self.assertEqual(core.state()['fail'], {})
    def test_첫날_방을_못_열었으면_다음_날_첫날부터(self):
        day = lambda n: (dt.date.today() - dt.timedelta(days=n)).isoformat(); key = lambda n: day(n).replace('-', '') + '_090000111'
        a = dict(chat=chat('교사가', '사진', day=day(1)), items=[item(key(1), RED, day=day(1))]); b = dict(chat=chat('교사나', day=day(0)), items=[item(key(0), BLUE, day=day(0))])
        self.assertEqual(self.run_engine(a, b, since='', closed=[A]), 1, self.out); s = core.state(); self.assertEqual(s['begin'][A], day(0)); s['begin'][A] = day(1)      # 하루 지난 것처럼
        with open(core.STATE, 'w', encoding='utf-8') as f: json.dump(s, f, ensure_ascii=False)
        self.assertEqual(self.run_engine(a, b, since=''), 0, self.out); self.assertEqual(self.kept(A), [sha(RED)], self.out); self.assertEqual(core.state()['begin'][A], day(1))
    def test_성공한_적_없는_방도_빠진_날부터(self):
        y = (dt.date.today() - dt.timedelta(days=1)).isoformat(); a = dict(chat=chat('교사가', '사진', day=y), items=[item(y.replace('-', '') + '_090000111', RED, day=y)])
        self.assertEqual(self.run_engine(a, a, since='', back=y, rooms=(A,)), 0, self.out); self.assertEqual(self.kept(A), [sha(RED)], self.out)

if __name__ == '__main__': unittest.main(verbosity=2, warnings='ignore')
