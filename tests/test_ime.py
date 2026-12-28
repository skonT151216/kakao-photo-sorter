"""진짜 한국어 입력기로 '음악'을 치면서 조합 중인 글자의 크기, 미리 보기, 끝맺기를 확인."""
import os, sys, time, ctypes
sys.stdout.reconfigure(encoding='utf-8'); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import tkinter as tk, app, ime
from tkinter import ttk
from PIL import ImageGrab
u = ctypes.WinDLL('user32'); u.LoadKeyboardLayoutW.restype = ctypes.c_void_p; u.ActivateKeyboardLayout.argtypes = [ctypes.c_void_p, ctypes.c_uint]
w = app.root(); w.geometry('700x160+100+100'); w.attributes('-topmost', True); v = tk.StringVar(); e = ttk.Entry(w, textvariable=v, font=(app.F, 26)); e.pack(fill='x', padx=20, pady=20)
def wait(s):
    t = time.time()
    while time.time() - t < s: w.update(); time.sleep(0.01)
def key(k): u.keybd_event(k, 0, 0, 0); wait(0.05); u.keybd_event(k, 0, 2, 0); wait(0.15)
def shot(): x, y = e.winfo_rootx() + 8, e.winfo_rooty() + 7; return ImageGrab.grab((x, y, x + e.winfo_width() - 16, y + e.winfo_height() - 14)).convert('L')
def height(full, now):
    """끝맺은 화면의 마지막 글자 자리에서, 두 화면의 글자 높이를 잼"""
    ink = lambda im, x: [y for y in range(im.height) if im.getpixel((x, y)) < 120]
    X = [x for x in range(full.width) if ink(full, x)]; a = b = X[-1]
    while a > 0 and any(ink(full, x) for x in range(max(0, a - 3), a)): a -= 1
    tall = lambda im: (lambda Y: max(Y) - min(Y) + 1 if Y else 0)([y for x in range(a + 2, b) for y in ink(im, x)]); return tall(full), tall(now)
wait(1); u.SetForegroundWindow(ctypes.c_void_p(int(w.wm_frame(), 16))); e.focus_force(); wait(1)
h = u.LoadKeyboardLayoutW('00000412', 1); print('자판', hex(h or 0)); u.ActivateKeyboardLayout(h, 0); wait(1)
def typed(s):
    for c in s: key(ord(c.upper()))
typed('dkr'); print('처음', repr(e.get()), repr(ime.composing(e)))
if not ime.composing(e):
    v.set(''); key(0x15); wait(0.5); typed('dkr'); print('한글로 바꾼 뒤', repr(e.get()), repr(ime.composing(e)))
assert ime.composing(e) == '악', '한국어 입력기가 없어 시험하지 못함'
one = shot(); ime.commit(e); print('끝맺음', repr(e.get())); assert e.get() == '악' and not ime.composing(e)
e.icursor(0); wait(0.3); print('고치기 전: 다 쓴 글자 높이 %d, 조합 중 %d' % height(shot(), one))
v.set('3학년 학급밴드'); e.icursor('end'); got = []; ime.watch(e, lambda: got.append(ime.text(e))); wait(0.5); typed('dmadkr'); one = shot()
print(repr(e.get()), repr(ime.composing(e)), repr(ime.text(e)), got); assert ime.text(e) == '3학년 학급밴드음악' and got[-1] == '3학년 학급밴드음악'
lf = ime.LOGFONT(); ime._with(e, lambda c: ime.imm.ImmGetCompositionFontW(c, ctypes.byref(lf))); print(lf.height, lf.face); assert lf.face == ime.tkfont.Font(font=e.cget('font')).actual()['family'] and abs(lf.height) > 20
ime.commit(e); assert e.get() == '3학년 학급밴드음악', e.get(); wait(0.3); assert e.get() == '3학년 학급밴드음악', e.get(); e.icursor(0); wait(0.3); full, now = height(shot(), one); print('고친 뒤: 다 쓴 글자 높이 %d, 조합 중 %d' % (full, now)); assert abs(full - now) <= full * 0.2
print('OK')
