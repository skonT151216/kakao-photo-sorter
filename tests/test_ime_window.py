"""진짜 윈도우 화면에서 진짜 한국어 입력기로: 마지막 글자를 조합하는 중에 마우스로 누르기, Enter, 두 번 누르기, 설정 창의 폴더 칸, NFC·NFD 붙여넣기.
키보드와 마우스는 윈도우에 직접 보냄. 자료는 모두 지어낸 것"""
import os, sys, glob, time, ctypes, tempfile, unicodedata
sys.stdout.reconfigure(encoding='utf-8'); h = tempfile.mkdtemp(); os.environ['HOME'] = os.environ['USERPROFILE'] = h      # 실제 설정과 기록은 건드리지 않음
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import core, app, ime
from PIL import Image, ImageGrab
u = ctypes.WinDLL('user32'); u.LoadKeyboardLayoutW.restype = ctypes.c_void_p; u.ActivateKeyboardLayout.argtypes = [ctypes.c_void_p, ctypes.c_uint]; u.SetForegroundWindow.argtypes = [ctypes.c_void_p]
A = '시험방 하나'; K, T = os.path.join(h, 'keep'), os.path.join(h, 'target'); os.makedirs(T); core.save_settings(dict(core.DEFAULT, rooms=[A], keep=K, target=T, auto=False)); L = []; os.makedirs(os.path.join(K, A, '대화'))
for i, (day, times) in enumerate((('01', [9]), ('02', [9]), ('03', [9]), ('04', [9, 14]))):
    L.append('--------------- 2026년 12월 %d일 화요일 ---------------' % int(day))
    for hh in times:
        p = os.path.join(K, A, '사진', '2026-12-' + day); os.makedirs(p, exist_ok=True); Image.new('RGB', (400, 300), (40 + i * 50, hh * 15, 120)).save(os.path.join(p, 'KakaoTalk_202612%s_%02d0000111_00.jpg' % (day, hh))); L.append('[교사%s] [%s %d:00] 사진' % ('가' if hh < 12 else '나', '오전' if hh < 12 else '오후', (hh - 1) % 12 + 1))
with open(os.path.join(K, A, '대화', '대화_20261204_180000.txt'), 'w', encoding='utf-8-sig') as f: f.write('\n'.join(L))
said = []; bad = []; app.register = lambda c: None; app.old_task = lambda: False
for n in ('showinfo', 'showwarning', 'showerror'): setattr(app.messagebox, n, lambda title, text='', n=n, **k: said.append((n, text)))
def check(name, ok, info=''): print('통과' if ok else '실패', name, info, flush=True); bad.append(name) if not ok else None
def every(x): yield x; yield from (z for y in x.winfo_children() for z in every(y))
def tree(): return {d: len(os.listdir(os.path.join(T, d))) for d in sorted(os.listdir(T))}
def shot(n):
    d = os.environ.get('SHOT')
    if d: os.makedirs(d, exist_ok=True); ImageGrab.grab().save(os.path.join(d, 'ime_%s.png' % n))
w = app.root(); w.geometry('200x80+0+0')
def drive(g):
    """단계가 돌려준 초만큼 기다리거나, 조건이 될 때까지(20초) 화면을 돌리며 기다림"""
    try: f = next(g)
    except StopIteration: return
    if not callable(f): w.after(int(f * 1000), lambda: drive(g)); return
    end = time.time() + 20
    def tick(): drive(g) if f() or time.time() > end else w.after(50, tick)
    w.after(50, tick)
def top(): return next((c for c in w.winfo_children() if c.winfo_class() == 'Toplevel' and c.winfo_exists()), None)
def front(t, e): t.attributes('-topmost', True); t.lift(); u.SetForegroundWindow(int(t.wm_frame(), 16)); e.focus_force()
def typed(s):
    for c in s:
        k = 0x20 if c == ' ' else ord(c.upper()); u.keybd_event(k, 0, 0, 0); yield 0.04; u.keybd_event(k, 0, 2, 0); yield 0.12
def click(b, times=1):
    u.SetCursorPos(b.winfo_rootx() + b.winfo_width() // 2, b.winfo_rooty() + b.winfo_height() // 2); yield 0.2
    for _ in range(times): u.mouse_event(2, 0, 0, 0, 0); yield 0.03; u.mouse_event(4, 0, 0, 0, 0); yield 0.05
def go(t): return next(x for x in every(t) if x.winfo_class() == 'TButton' and str(x.cget('text')).startswith('고른') and x.cget('text').endswith('정리'))
def preview(t): return next(x.cget('text') for x in every(t) if x.winfo_class() == 'Label' and str(x.cget('text')).startswith(('만들 폴더', '이름을 넣으면')))
def steps():
    try:
        yield top; t = top(); U = t.ui; e = U['entry']; yield 0.8; front(t, e); yield 0.8; hkl = u.LoadKeyboardLayoutW('00000412', 1); u.ActivateKeyboardLayout(hkl, 0); yield 1
        yield from typed('rk'); print('자판', hex(hkl or 0), '처음', repr(e.get()), repr(ime.composing(e)))
        if not ime.composing(e): u.keybd_event(0x15, 0, 0, 0); u.keybd_event(0x15, 0, 2, 0); yield 0.5; U['var'].set(''); yield from typed('rk'); print('한글로 바꾼 뒤', repr(e.get()), repr(ime.composing(e)))
        assert ime.composing(e) == '가', '한국어 입력기가 없어 시험하지 못함'
        ime.commit(e); U['var'].set(''); yield 0.3; idle = lambda: not U['st']['busy']
        for name, day in (('마우스로 누르기', 1), ('Enter', 2), ('두 번 누르기', 3)):
            front(t, e); yield 0.4; yield from typed('qufwkfl rhksckf'); comp = ime.composing(e); yield 0.2
            check(name + ': 마지막 글자가 조합 중', comp == '찰', repr((e.get(), comp))); check(name + ': 미리 보기', preview(t) == '만들 폴더: 12.%d 별자리 관찰' % day, preview(t)); shot(str(day))
            if name == 'Enter': u.keybd_event(0x0D, 0, 0, 0); yield 0.05; u.keybd_event(0x0D, 0, 2, 0)
            else: yield from click(go(t), 2 if day == 3 else 1)
            yield lambda: idle() and len(tree()) >= day; yield 0.8
            check(name + ': 폴더 이름', tree() == {'12.%d 별자리 관찰' % (i + 1): 1 for i in range(day)}, tree()); check(name + ': 다음 이름 칸이 비어 있음', e.get() == '' and not ime.composing(e), repr((e.get(), ime.composing(e))))
        # 실제 NTFS 에 같은 이름을 NFC 와 NFD 로 붙여넣음
        for form, n in (('NFC', 1), ('NFD', 2)):
            front(t, e); yield 0.3; s = unicodedata.normalize(form, '합창'); w.clipboard_clear(); w.clipboard_append(s); w.update(); e.selection_range(0, 'end'); e.event_generate('<<Paste>>'); yield 0.3; got = e.get(); shot('paste_' + form)
            check(form + ' 붙여넣기', got == s, ascii(got)); yield from click(go(t)); yield lambda: sum(v for k, v in tree().items() if k.startswith('12.4')) == n; yield 0.5
        check('NFC·NFD 가 한 폴더', {k: v for k, v in tree().items() if k.startswith('12.4')} == {'12.4 합창': 2}, {ascii(k): v for k, v in tree().items()}); check('안내 창 없음', not said, said)
        yield lambda: top() is None
        # 설정 창: 폴더 칸에서 조합 중에 저장을 누름
        os.makedirs(os.path.join(h, '사진폴더')); w.after(10, lambda: app.settings_window(w)); yield top; t = top(); yield 0.8; E = [x for x in every(t) if x.winfo_class() == 'TEntry'][1]; E.delete(0, 'end'); E.insert(0, os.path.join(h, '사진폴')); front(t, E); E.icursor('end'); yield 0.5
        yield from typed('ej'); check('설정: 조합 중', ime.composing(E) == '더', repr(ime.composing(E))); shot('settings'); yield from click(next(x for x in every(t) if x.winfo_class() == 'TButton' and x.cget('text') == '저장')); yield lambda: top() is None or said; yield 0.5
        check('설정: 폴더와 방 이름', core.CONF['target'] == os.path.join(h, '사진폴더') and core.CONF['rooms'] == [A], (os.path.basename(core.CONF['target']), core.CONF['rooms'], said))
    except BaseException: import traceback; traceback.print_exc(file=sys.stdout); shot('error'); bad.append('오류')
    finally: print('OK' if not bad else '실패 %d' % len(bad), flush=True); os._exit(1 if bad else 0)
w.after(150000, lambda: (shot('timeout'), print('시간 초과', flush=True), os._exit(1))); w.after(300, lambda: drive(steps())); app.name_window(w); w.mainloop()
