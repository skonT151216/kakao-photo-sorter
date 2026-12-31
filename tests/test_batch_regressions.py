"""1.3.1 회귀 시험: 묶음 미리 고르기, 빠진 사진 알림, 이름의 한글 모양, 중복과 재실행, 두 방의 같은 묶음 번호. (자료는 모두 지어낸 것)"""
import os, sys, glob, json, hashlib, shutil, subprocess, tempfile, unicodedata, unittest, datetime as dt
if sys.stdout: sys.stdout.reconfigure(encoding='utf-8')
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'); sys.path.insert(0, SRC)
HOME = tempfile.mkdtemp(); os.environ['HOME'] = os.environ['USERPROFILE'] = HOME      # 실제 설정과 기록은 건드리지 않음
import core, app, ime
from PIL import Image
A, B = '시험방 하나', '시험방 둘'; TODAY = dt.date.today().strftime('%Y%m%d'); DAY = '20261224'; FD = '12.24 '
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
nfd = lambda s: unicodedata.normalize('NFD', s)

class Case(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.K, self.T = os.path.join(self.d, 'keep'), os.path.join(self.d, 'target'); os.makedirs(self.T)
        for f in glob.glob(os.path.join(core.HOME, '*')): os.remove(f)
        core.save_settings(dict(core.DEFAULT, rooms=[A], keep=self.K, target=self.T, auto=False)); self.n = 0
    def photo(self, room, key, count=1, same=False):
        p = os.path.join(self.K, room, '사진', '%s-%s-%s' % (key[:4], key[4:6], key[6:8])); os.makedirs(p, exist_ok=True); out = []
        for i in range(count):
            if not (same and i): self.n += 1
            f = os.path.join(p, 'KakaoTalk_%s_%02d.jpg' % (key, i)); Image.new('RGB', (64, 48), (self.n * 37 % 256, self.n * 11 % 256, 99)).save(f); out.append(f)
        return out
    def chat(self, room, lines, day=DAY, name=None):
        p = os.path.join(self.K, room, '대화'); os.makedirs(p, exist_ok=True); t = ['--------------- %s년 %d월 %d일 목요일 ---------------' % (day[:4], int(day[4:6]), int(day[6:]))]
        for hh, mm, who, x in lines: t.append('[%s] [%s %d:%02d] %s' % (who, '오전' if hh < 12 else '오후', (hh - 1) % 12 + 1, mm, x))
        open(os.path.join(p, '대화_%s.txt' % (name or day + '_180000')), 'w', encoding='utf-8-sig', newline='').write('\r\n'.join(t))
    def tree(self): return {d: sorted(os.listdir(os.path.join(self.T, d))) for d in sorted(os.listdir(self.T))}
    def bundles(self, room, L, day=DAY):
        """L: (시, 분, 사람, 장수, 설명)"""
        chat = []
        for hh, mm, who, n, cap in L:
            self.photo(room, '%s_%02d%02d00111' % (day, hh, mm), n); chat.append((hh, mm, who, '사진 %d장' % n if n > 1 else '사진'))
            if cap: chat.append((hh, mm, who, cap))
        self.chat(room, chat, day)
    groups = lambda self: [[r['key'][9:13] for r in g] for g in core.similar(core.waiting(True))]

class Batch(Case):
    def test_설명없는_묶음이_두_활동을_잇지_않음(self):
        self.bundles(A, [(9, 0, '교사가', 1, '별자리 관찰'), (9, 28, '교사가', 1, ''), (9, 55, '교사가', 1, '합창')])
        for g in self.groups(): self.assertFalse({'0900', '0955'} <= set(g), g)
        self.assertEqual(self.groups()[0], ['0900'])
    def test_설명없는_묶음_여럿이_이어져도(self):
        self.bundles(A, [(9, 0, '교사가', 1, '별자리 관찰'), (9, 20, '교사가', 1, ''), (9, 45, '교사가', 1, ''), (10, 10, '교사가', 1, ''), (10, 30, '교사가', 1, '합창')])
        for g in self.groups(): self.assertFalse({'0900', '1030'} <= set(g), g)
    def test_한_활동에만_가까운_것은_함께_고름(self):
        self.bundles(A, [(9, 0, '교사가', 1, '별자리 관찰'), (9, 10, '교사가', 1, ''), (9, 25, '교사가', 1, ''), (11, 0, '교사가', 1, '합창')])
        self.assertEqual(self.groups(), [['0900', '0910', '0925'], ['1100']])
    def test_고른_것만_복사(self):
        self.bundles(A, [(9, 0, '교사가', 2, '별자리 관찰'), (9, 28, '교사가', 3, ''), (9, 55, '교사가', 1, '합창')]); src = {f: sha(f) for f in glob.glob(self.K + '/*/사진/*/*')}
        core.decide_many([DAY + '_090000111', DAY + '_092800111'], '별자리 관찰')
        self.assertEqual({d: len(x) for d, x in self.tree().items()}, {FD + '별자리 관찰': 5}); self.assertEqual([r['key'][9:13] for r in core.waiting(True)], ['0955'])
        self.assertEqual(src, {f: sha(f) for f in src}); self.assertEqual(sorted(src[f] for f in src if '_0955' not in f), sorted(sha(f) for f in glob.glob(self.T + '/*/*')))

class Missing(Case):
    def test_한_장도_못_받은_방을_알림(self):
        core.save_settings(dict(core.CONF, rooms=[A, B]))
        self.bundles(A, [(8, 0, '교사가', 1, '')], TODAY); self.chat(B, [(0, 1, '교사나', '사진 2장')], TODAY)
        out = app.sort_only(); self.assertTrue(any(B in x and '사진 2장' in x for x in out), out); self.assertFalse(any(A in x for x in out), out)
        self.assertIn(B, app.report(out))
    def test_여러_방이_빠져도_방마다_보임(self):
        core.save_settings(dict(core.CONF, rooms=[A, B]))
        self.chat(A, [(0, i, '이름이 아주 긴 선생님%d' % i, '사진 2장') for i in range(1, 40)], TODAY); self.chat(B, [(0, 1, '교사나', '사진 2장')], TODAY)
        t = app.report(app.sort_only()); self.assertIn(A, t); self.assertIn(B, t); self.assertLess(len(t), 400)
    def test_시작하기_전_사진은_알리지_않음(self):
        y = (dt.date.today() - dt.timedelta(days=1)).strftime('%Y%m%d'); self.chat(A, [(9, 0, '교사가', '사진 2장')], y, TODAY + '_180000')
        self.assertEqual(app.sort_only(), []); self.assertEqual(core.missing(), [])
    def test_다_받았으면_조용함(self):
        self.bundles(A, [(0, 1, '교사가', 2, '')], TODAY); self.assertEqual(app.sort_only(), [])
    def test_첫날_실패한_방은_그날부터_다시(self):
        y = (dt.date.today() - dt.timedelta(days=1)).strftime('%Y%m%d'); self.chat(A, [(9, 0, '교사가', '사진 2장')], y); self.assertEqual(core.back([A]), ['%s-%s-%s' % (y[:4], y[4:6], y[6:])])

class Names(Case):
    def test_NFC와_NFD는_한_폴더(self):
        self.bundles(A, [(9, 0, '교사가', 1, ''), (11, 0, '교사나', 1, '')])
        core.decide(DAY + '_090000111', '별자리 관찰'); core.decide(DAY + '_110000111', nfd('별자리 관찰'))
        self.assertEqual(self.tree(), {FD + '별자리 관찰': ['별자리 관찰_01.jpg', '별자리 관찰_02.jpg']})
    def test_이미_있는_NFD_폴더를_그대로_씀(self):
        os.makedirs(os.path.join(self.T, nfd(FD + '합창'))); self.bundles(A, [(9, 0, '교사가', 1, '')]); core.decide(DAY + '_090000111', '합창')
        self.assertEqual(len(os.listdir(self.T)), 1); self.assertEqual(sum(map(len, self.tree().values())), 1)
    def test_보이지_않는_글자와_긴_이름(self):
        self.assertEqual(core.clean('별자리\u200b 관찰\ufeff'), '별자리 관찰'); n = core.clean('가' * 59 + ' 나다'); self.assertEqual(n, n.strip())
    def test_NFD로_온_설명도_읽음(self):
        self.bundles(A, [(9, 0, '교사가', 1, nfd('1-2(3교시) 과학 탐구 수업'))]); core.run(); self.assertEqual(self.tree(), {FD + '과학 탐구 수업': ['1-2_3교시_과학 탐구 수업_01.jpg']})

class Repeat(Case):
    def test_한_묶음의_같은_사진은_한_장(self):
        k = DAY + '_090000111'; f = self.photo(A, k, 2, same=True); self.assertEqual(sha(f[0]), sha(f[1])); self.chat(A, [(9, 0, '교사가', '사진 2장')])
        core.decide(k, '별자리 관찰'); self.assertEqual(self.tree(), {FD + '별자리 관찰': ['별자리 관찰_01.jpg']}); self.assertEqual(sha(glob.glob(self.T + '/*/*')[0]), sha(f[0]))
        self.assertEqual(core.load()[k]['files'], ['별자리 관찰_01.jpg'])
    def other(self, code):
        """같은 설정을 쓰는 다른 프로세스"""
        p = subprocess.run([sys.executable, '-X', 'utf8', '-c', 'import sys; sys.path.insert(0, sys.argv[1]); import core; ' + code, SRC], capture_output=True, encoding='utf-8'); self.assertEqual(p.returncode, 0, p.stderr)
    def test_다른_창이_먼저_정리한_묶음(self):
        self.bundles(A, [(9, 0, '교사가', 1, ''), (11, 0, '교사나', 1, '')]); k = DAY + '_090000111'; seen = [r['key'] for r in core.waiting(True)]; self.assertIn(k, seen)
        self.other("core.decide('%s', '먼저 정한 이름')" % k); t, s = self.tree(), core.load()[k]
        self.assertEqual(core.decide_many(seen, '나중 이름'), [k]); u = self.tree(); self.assertEqual(u[FD + '먼저 정한 이름'], t[FD + '먼저 정한 이름']); self.assertEqual(u[FD + '나중 이름'], ['나중 이름_01.jpg']); self.assertEqual(core.load()[k], s)
        self.assertEqual(core.skip_many([k]), [k]); self.assertEqual(core.load()[k], s)
    def test_다른_창이_뺀_묶음(self):
        self.bundles(A, [(9, 0, '교사가', 1, '')]); k = DAY + '_090000111'; self.other("core.skip('%s')" % k); s = core.load()
        self.assertEqual(core.decide_many([k], '나중 이름'), [k]); self.assertEqual((self.tree(), core.load()), ({}, s))

class TwoRooms(Case):
    k = DAY + '_090000111'
    def setUp(self):
        super().setUp(); core.save_settings(dict(core.CONF, rooms=[A, B]))
    def test_번호가_같고_내용이_다른_두_방(self):
        self.photo(A, self.k); self.photo(B, self.k); self.chat(A, [(9, 0, '교사가', '사진'), (9, 0, '교사가', '1-1(1교시) 과학 탐구 수업')]); self.chat(B, [(9, 0, '교사나', '사진')])
        core.run(); W = core.waiting(True); self.assertEqual([(r['room'], r['key'][:18]) for r in W], [(B, self.k)]); core.decide(W[0]['key'], '합창')
        self.assertEqual({d: len(x) for d, x in self.tree().items()}, {FD + '과학 탐구 수업': 1, FD + '합창': 1}); self.assertEqual(len({sha(f) for f in glob.glob(self.T + '/*/*')}), 2)
        self.assertEqual(sorted(v['room'] for v in core.load().values()), sorted([A, B])); s = core.load()
        for rooms in ([B, A], [B], [A]):      # 방 순서를 바꾸거나 빼도 다시 묻거나 다시 넣지 않음
            core.save_settings(dict(core.CONF, rooms=rooms)); core.run(); self.assertEqual((core.waiting(True), core.load()), ([], s))
    def test_같은_사진이_두_방에_있으면_한_번만(self):
        f = self.photo(A, self.k)[0]; self.photo(B, self.k); g = f.replace(A, B); shutil.copyfile(f, g); self.chat(A, [(9, 0, '교사가', '사진')]); self.chat(B, [(9, 0, '교사가', '사진')])
        self.assertEqual(len(core.waiting(True)), 1); core.decide(self.k, '합창'); core.run(); self.assertEqual((core.waiting(True), len(self.tree())), ([], 1))
    def test_1_3_0_기록을_이어_씀(self):
        self.photo(A, self.k); self.photo(B, self.k); self.chat(A, [(9, 0, '교사가', '사진')]); self.chat(B, [(9, 0, '교사나', '사진')])
        core.save({self.k: dict(status='올림', folder=FD + '합창', files=['합창_01.jpg'], md5=[core.md5(glob.glob(os.path.join(self.K, A, '사진', '*', '*'))[0])], who='교사가', how='직접 정함')})
        self.assertEqual([r['room'] for r in core.waiting(True)], [B]); core.save_settings(dict(core.CONF, rooms=[B, A])); self.assertEqual([r['room'] for r in core.waiting(True)], [B])
    def test_둘째_방만_못_받으면_둘째_방을_알림(self):
        k = TODAY + '_000100111'; self.photo(A, k); self.chat(A, [(0, 1, '교사가', '사진')], TODAY); self.chat(B, [(0, 1, '교사나', '사진')], TODAY)
        json.dump(dict(rooms={}, done={k: dict(n=1, files=['x.jpg'], kept=True, room=A, item='')}), open(core.STATE, 'w', encoding='utf-8'))
        self.assertEqual([m[2] for m in core.missing()], [B])

class Ime(unittest.TestCase):
    """윈도우 입력기를 흉내 낸 가짜로 ime.commit 의 순서만 확인 (진짜 입력기 시험은 test_ime.py)"""
    def setUp(self):
        import tkinter as tk
        self.w = tk.Tk(); self.w.geometry('300x120+20+20'); self.e, self.f = tk.Entry(self.w), tk.Entry(self.w); self.e.pack(); self.f.pack(); self.w.update(); self.e.focus_force(); self.w.update()
        self.comp = ''; self.old = (ime._comp, ime._notify); ime._comp = lambda e: self.comp
    def tearDown(self): ime._comp, ime._notify = self.old; self.w.destroy()
    def ime(self, late, works=True):
        def notify(e, how):
            c, self.comp = self.comp, self.comp if how == 1 and not works else ''
            if how == 1 and works: self.w.after(late, lambda: self.w.focus_get().insert('insert', c))
        ime._notify = notify
    def settle(self):
        import time
        t = time.time()
        while time.time() - t < 0.7: self.w.update(); time.sleep(0.01)
        return self.e.get()
    def test_끝맺는_때가_달라도_한_번만_들어감(self):
        for late, works in ((0, True), (60, True), (200, True), (0, False)):
            self.e.delete(0, 'end'); self.e.insert(0, '별자리 관'); self.comp = '찰'; self.ime(late, works); ime.commit(self.e); self.assertEqual(self.e.get(), '별자리 관찰', (late, works)); self.assertEqual(self.settle(), '별자리 관찰', (late, works))
    def test_다른_칸의_조합은_가져오지_않음(self):
        self.f.focus_force(); self.w.update(); self.f.insert(0, '사진폴'); self.comp = '더'; self.ime(0); ime.commit(self.e); self.assertEqual(self.e.get(), ''); ime.commit(self.f); self.assertEqual(self.f.get(), '사진폴더')

if __name__ == '__main__': unittest.main(verbosity=2, warnings='ignore')
