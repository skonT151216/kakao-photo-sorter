"""진짜 한국어 입력기로 '음악'을 치면서 조합 중인 글자의 크기, 미리 보기, 끝맺기를 확인. 화면은 ime_*.png 로 남김"""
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
def shot(n): x, y = w.winfo_rootx(), w.winfo_rooty(); ImageGrab.grab((x, y, x + 700, y + 160)).save('ime_%s.png' % n)
wait(1); u.SetForegroundWindow(ctypes.c_void_p(int(w.wm_frame(), 16))); e.focus_force(); wait(1)
h = u.LoadKeyboardLayoutW('00000412', 1); print('자판', hex(h or 0)); u.ActivateKeyboardLayout(h, 0); wait(1)
def typed(s):
    for c in s: key(ord(c.upper()))
typed('dkr'); print('처음', repr(e.get()), repr(ime.composing(e)))
if not ime.composing(e):
    v.set(''); key(0x15); wait(0.5); typed('dkr'); print('한글로 바꾼 뒤', repr(e.get()), repr(ime.composing(e)))
assert ime.composing(e) == '악', '한국어 입력기가 없어 시험하지 못함'
shot('before'); ime.commit(e); print('끝맺음', repr(e.get())); assert e.get() == '악' and not ime.composing(e)
v.set('3학년 학급밴드'); e.icursor('end'); got = []; ime.watch(e, lambda: got.append(ime.text(e))); wait(0.5); typed('dmadkr'); shot('after')
print(repr(e.get()), repr(ime.composing(e)), repr(ime.text(e)), got); assert ime.text(e) == '3학년 학급밴드음악' and got[-1] == '3학년 학급밴드음악'
lf = ime.LOGFONT(); ime._with(e, lambda c: ime.imm.ImmGetCompositionFontW(c, ctypes.byref(lf))); print(lf.height, lf.face); assert lf.face == ime.tkfont.Font(font=e.cget('font')).actual()['family'] and abs(lf.height) > 20
ime.commit(e); assert e.get() == '3학년 학급밴드음악', e.get(); wait(0.3); assert e.get() == '3학년 학급밴드음악', e.get(); shot('done'); print('OK')
