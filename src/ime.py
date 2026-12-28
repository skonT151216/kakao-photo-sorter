# -*- coding: utf-8 -*-
"""한글 입력 다듬기. Tk 입력 칸은 조합 중인 글자를 윈도우 기본 글꼴로 작게 그리고, 조합이 끝나기 전에는 값에 넣지 않음"""
from tkinter import font as tkfont
try:
    import ctypes; from ctypes import wintypes as W
    class LOGFONT(ctypes.Structure):
        _fields_ = [(n, W.LONG) for n in ('height', 'width', 'escapement', 'orientation', 'weight')] + [(n, W.BYTE) for n in ('italic', 'underline', 'strikeout', 'charset', 'outprec', 'clipprec', 'quality', 'pitch')] + [('face', W.WCHAR * 32)]
    imm, user = ctypes.WinDLL('imm32'), ctypes.WinDLL('user32')
    P, D = ctypes.c_void_p, W.DWORD
    for f, r, a in ((imm.ImmGetContext, P, [P]), (imm.ImmReleaseContext, W.BOOL, [P, P]), (imm.ImmSetCompositionFontW, W.BOOL, [P, P]), (imm.ImmGetCompositionFontW, W.BOOL, [P, P]),
                    (imm.ImmGetCompositionStringW, W.LONG, [P, D, P, D]), (imm.ImmNotifyIME, W.BOOL, [P, D, D, D]), (user.GetFocus, P, [])): f.restype, f.argtypes = r, a
except (ImportError, AttributeError, OSError): imm = None          # 윈도우가 아님

def _with(e, job, other=None):
    if not imm: return other
    try:
        h = user.GetFocus() or e.winfo_id(); c = imm.ImmGetContext(h)
        if not c: return other
        try: return job(c)
        finally: imm.ImmReleaseContext(h, c)
    except Exception: return other

def fit(e):
    """조합 중인 글자를 입력 칸과 같은 글꼴·크기로"""
    a = tkfont.Font(root=e, font=e.cget('font')).actual(); s = a['size']
    lf = LOGFONT(height=-round(s * e.winfo_fpixels('1i') / 72) if s > 0 else s, weight=700 if a['weight'] == 'bold' else 400, charset=1, quality=5, face=a['family'][:31]) if imm else None
    return _with(e, lambda c: bool(imm.ImmSetCompositionFontW(c, ctypes.byref(lf))), False)

def composing(e):
    """지금 조합 중인 글자. 없으면 빈 글"""
    def job(c):
        n = imm.ImmGetCompositionStringW(c, 8, None, 0)
        if n <= 0: return ''
        b = ctypes.create_unicode_buffer(n // 2 + 1); imm.ImmGetCompositionStringW(c, 8, b, n); return b.value
    return _with(e, job, '')

def text(e):
    """입력 칸의 글에 조합 중인 글자까지 더한 것"""
    t, c = e.get(), composing(e)
    if not c: return t
    i = j = e.index('insert')
    if e.selection_present(): i, j = e.index('sel.first'), e.index('sel.last')
    return t[:i] + c + t[j:]

def commit(e):
    """조합 중인 글자를 끝맺어 입력 칸에 넣음"""
    want = text(e)
    if want == e.get(): return
    _with(e, lambda c: imm.ImmNotifyIME(c, 0x15, 1, 0)); e.update()
    if e.get() != want:                                   # 입력기가 끝맺지 않으면 조합을 버리고 직접 넣음
        _with(e, lambda c: imm.ImmNotifyIME(c, 0x15, 4, 0)); e.update(); e.delete(0, 'end'); e.insert(0, want)

def watch(e, changed=lambda: None):
    """입력 칸이 있는 동안 글꼴을 맞추고, 조합 중인 글자가 바뀌면 changed 를 부름"""
    last = [None]
    def tick():
        if not e.winfo_exists(): return
        if e.focus_get() is e:
            c = composing(e)
            if not c: fit(e)
            if c != last[0]: last[0] = c; changed()
        e.after(80, tick)
    e.bind('<FocusIn>', lambda _: fit(e), add='+'); tick()
