"""실제 앱 화면: '받은 사진만 정리'의 빠진 방 표시, 미리 고르기, 고른 것만 복사, 두 번 누르기, 다른 창이 먼저 정리한 묶음. (자료는 모두 지어낸 것)"""
import os, sys, glob, hashlib, subprocess, tempfile, time, datetime as dt
if sys.stdout: sys.stdout.reconfigure(encoding='utf-8')
SRC = os.path.abspath(os.environ.get('KPS_SRC') or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src')); sys.path.insert(0, SRC)
h = tempfile.mkdtemp(); os.environ['HOME'] = os.environ['USERPROFILE'] = h      # 실제 설정과 기록은 건드리지 않음
import core, app
from PIL import Image, ImageGrab
K, T, A, B = h + '/keep', h + '/target', '시험방 하나', '시험방 둘'; os.makedirs(T); core.save_settings(dict(core.DEFAULT, rooms=[A, B], keep=K, target=T, auto=False)); today = dt.date.today()
D = today.strftime('%Y%m%d'); head = '--------------- %d년 %d월 %d일 요일 ---------------' % (today.year, today.month, today.day); L = []
for i, (hh, mm, n, cap) in enumerate(((9, 0, 2, '별자리 관찰'), (9, 28, 1, ''), (9, 55, 3, '합창'))):
    p = '%s/%s/사진/%s' % (K, A, today.isoformat()); os.makedirs(p, exist_ok=True); L.append('[교사가] [오전 %d:%02d] 사진%s' % (hh, mm, ' %d장' % n if n > 1 else ''))
    for j in range(n): Image.new('RGB', (400, 300), (40 + i * 80, 60 + j * 50, 150)).save('%s/KakaoTalk_%s_%02d%02d00111_%02d.jpg' % (p, D, hh, mm, j))
    if cap: L.append('[교사가] [오전 %d:%02d] %s' % (hh, mm, cap))
for r, t in ((A, L), (B, ['[교사나] [오전 9:10] 사진 2장'])): os.makedirs('%s/%s/대화' % (K, r)); open('%s/%s/대화/대화_%s_120000.txt' % (K, r, D), 'w', encoding='utf-8-sig').write('\n'.join([head] + t))
sha = lambda: {f: hashlib.sha256(open(f, 'rb').read()).hexdigest() for f in glob.glob(K + '/*/사진/*/*')}; before = sha()
said = []; bad = []
for n in ('showinfo', 'showwarning', 'showerror'): setattr(app.messagebox, n, lambda title, text='', n=n, **k: said.append((n, text)))
app.check_update = lambda *a, **k: None
def check(name, ok, info=''): print('통과' if ok else '실패', name, info, flush=True); bad.append(name) if not ok else None
def every(x): yield x; yield from (z for y in x.winfo_children() for z in every(y))
def shot(n):
    d = os.environ.get('SHOT')
    if d: w.update(); ImageGrab.grab(**({} if os.name == 'nt' else dict(xdisplay=os.environ['DISPLAY']))).save(os.path.join(d, n + '.png'))
tree = lambda: {d[len(d.split(' ')[0]) + 1:]: len(os.listdir(T + '/' + d)) for d in sorted(os.listdir(T))}
w = app.root(); app.main_window(w)
def window(): return next((c for c in w.winfo_children() if c.winfo_class() == 'Toplevel' and hasattr(c, 'ui')), None)
def button(root, text): return next(x for x in every(root) if x.winfo_class() == 'TButton' and x.cget('text').startswith(text))
picked = lambda: sorted(k[9:13] for k, v in window().ui['on'].items() if v)
def drive(g):
    """단계마다 조건이 될 때까지 화면을 돌리며 기다림. 앱이 창을 띄우고 멈춰 있어도 이어지도록 after 로 움직임"""
    f = next(g, None); end = time.time() + 15
    def tick(): drive(g) if f() or time.time() > end else w.after(50, tick)
    if f: w.after(50, tick)
def steps():
    try:
        w.after(10, button(w, '받은 사진만 정리').invoke); yield window; yield lambda: True; text = ' '.join(x.cget('text') for x in every(w) if x.winfo_class() == 'Label'); shot('1_빠진방과_미리고르기')
        check('빠진 방이 결과 화면에 나옴', B in text and '사진 2장' in text and '받지 못한' in text)
        check('서로 다른 활동이 함께 골라지지 않음', not {'0900', '0955'} <= set(picked()), picked()); u = window().ui
        for k in u['on']:
            if u['on'][k] != (k[9:13] in ('0900', '0928')): u['flip'](k)
        u['var'].set('별자리 관찰'); shot('2_카드_바꿔_고름'); go = button(window(), '고른'); go.invoke(); go.invoke(); yield lambda: not u['st']['busy']; yield lambda: True
        check('고른 카드만 복사됨, 두 번 눌러도 한 번', tree() == {'별자리 관찰': 3}, tree()); check('남은 카드', [r['key'][9:13] for r in core.waiting(True)] == ['0955'])
        # 창을 열어 둔 사이 다른 프로세스가 먼저 정리
        k = D + '_095500111'; subprocess.run([sys.executable, '-X', 'utf8', '-c', 'import sys; sys.path.insert(0, sys.argv[1]); import core; core.decide(sys.argv[2], "합창 연습")', SRC, k], check=True, capture_output=True); t, s = tree(), core.load(); said.clear()
        u['var'].set('나중에 정한 이름'); button(window(), '고른').invoke(); yield lambda: window() is None; check('먼저 정리한 것을 바꾸거나 더하지 않음', (tree(), core.load()) == (t, s) and t['합창 연습'] == 3, tree()); check('이미 처리되었다고 알림', any('이미 처리' in x for _, x in said), said)
        check('원본 사진 그대로', sha() == before)
    except Exception: import traceback; traceback.print_exc(); bad.append('오류')
    finally: print('OK' if not bad else '실패 %d' % len(bad), flush=True); os._exit(1 if bad else 0)
w.after(200, lambda: drive(steps())); w.after(40000, lambda: (print('시간 초과', flush=True), os._exit(1))); w.mainloop()
