# -*- coding: utf-8 -*-
"""카톡 사진 정리 - 단톡방 사진을 저장하고 활동별 폴더로 정리하는 프로그램
  (인자 없음) 주 화면 / --auto 예약 실행 / --uninstall 제거. 설치 폴더 밖에서 열면 설치를 물음"""
import sys, os, re, subprocess, threading, queue, datetime as dt, glob, traceback
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import core, update, ime

NAME = '카톡 사진 정리'; TASK = '카톡 사진 정리'; VERSION = '1.3.1'
F = '맑은 고딕' if os.name == 'nt' else 'Noto Sans CJK KR'
BG, INK, SUB, LINE, BLUE, RED = '#ffffff', '#1f2328', '#5f6771', '#d9dde2', '#1a5fb4', '#b3261e'
DAYS = '월화수목금토일'
HERE = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
NOWIN = getattr(subprocess, 'CREATE_NO_WINDOW', 0)

# ---------------------------------------------------------------- 엔진 실행
ENG = []          # 돌고 있는 엔진 (창을 닫을 때 함께 멈춤)
def engine(*args, on=None):
    cmd = ['powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', os.path.join(HERE, 'engine.ps1'), *args]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, encoding='utf-8', errors='replace', creationflags=NOWIN)
    out = []; ENG.append(p)
    try:
        for l in p.stdout:
            l = l.rstrip('\r\n')
            if l.strip(): out.append(l); on and on(l)
        return p.wait(), out
    finally: ENG.remove(p)

def collect(rooms, since='', on=None, ask=False):
    """저장하고 정리까지. 돌려주는 값: 문제 설명 목록 (비어 있으면 성공)"""
    bad = []; core.LAST.clear()
    say = lambda l: on and on(l)
    if rooms:
        core.log('시작: 버전 %s, %s' % (VERSION, '버튼으로 실행' if ask else '예약 실행'))
        b = core.back(rooms)
        a = (['-Ask'] if ask else []) + (['-Back', '|'.join(b)] if any(b) else []) + ['-Rooms', '|'.join(rooms), '-Keep', core.CONF['keep']] + (['-Since', since] if since else []) + ([] if core.CONF['video'] else ['-NoVideo'])
        code, out = engine(*a, on=on)
        if code == 5: return ['이미 다른 실행이 진행 중입니다.']
        if code: bad += [re.sub(r'^\S+ \S+ ', '', l) for l in out if re.search(r'오류|주의', l)] or ['사진을 저장하지 못했습니다 (코드 %s)' % code]
    try:
        miss = core.run(); bad += core.PROBLEMS
        if not core.PROBLEMS: core.mark_sorted()
        say('활동별 정리 끝')
        if miss: bad.append(LOST + ' (다음 실행 때 다시 확인): ' + ', '.join(miss))   # 다음 날 실행이 전날부터 다시 훑음
    except Exception as x: core.log('오류: %s' % x); bad.append(str(x)); say('오류: %s' % x)
    return bad

LOST = '받지 못한 사진이나 동영상이 있습니다'
def report(bad):
    """결과 화면의 글. 빠진 것이 있는 방은 다른 문제에 밀려 잘리지 않게 따로 적음"""
    a, b = [x for x in bad if not x.startswith(LOST)], [x for x in bad if x.startswith(LOST)]
    return '\n'.join((['문제가 있었습니다: ' + ' / '.join(a)[:300]] if a else []) + b)
def sort_only():
    """카카오톡을 열지 않고 받아 둔 사진만 정리"""
    core.LAST.clear()
    try:
        miss = core.run(); return core.PROBLEMS + ([LOST + " ('지금 저장하고 정리'를 누르면 다시 받습니다): " + ', '.join(miss)] if miss else [])
    except Exception as x: core.log('오류: %s' % x); return [str(x)]
def summary():
    """이번에 정리한 결과 한 줄"""
    try: n = len(core.waiting(True))
    except Exception: n = 0
    up = core.LAST.get('up', 0)
    return ('새로 %d묶음을 정리했습니다.' % up if up else '새로 정리한 사진은 없습니다.') + (' 이름이 필요한 사진이 %d묶음 있습니다.' % n if n else '')

# ---------------------------------------------------------------- 예약
def exe(): return ('"%s"' % sys.executable, '--auto') if getattr(sys, 'frozen', False) else ('"%s"' % sys.executable, '"%s" --auto' % os.path.abspath(__file__))
def ps(script):
    p = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-Command', "[Console]::OutputEncoding=[Text.Encoding]::UTF8; $ErrorActionPreference='Stop'; " + script + '\nexit 0'],
                       capture_output=True, encoding='utf-8', errors='replace', creationflags=NOWIN)
    if p.returncode: raise RuntimeError((p.stderr or p.stdout).strip()[:300])
    return p.stdout
def task_script(c):
    prog, arg = exe(); d = ','.join(['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'][i] for i in c['days'])
    q = lambda t: "'" + t.replace("'", "''") + "'"
    return '\n'.join(["$u = \"$env:USERDOMAIN\\$env:USERNAME\"",
        '$a = New-ScheduledTaskAction -Execute %s -Argument %s' % (q(prog.strip('"')), q(arg)),
        '$t1 = New-ScheduledTaskTrigger -Weekly -DaysOfWeek %s -At %s' % (d, q(c['time'])),
        "$cl = Get-CimClass -Namespace ROOT\\Microsoft\\Windows\\TaskScheduler -ClassName MSFT_TaskSessionStateChangeTrigger",
        "$t2 = New-CimInstance -CimClass $cl -ClientOnly -Property @{ StateChange = [uint32]8; UserId = $u; Enabled = $true; Delay = 'PT1M' }",
        '$s = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 2)',
        '$p = New-ScheduledTaskPrincipal -UserId $u -LogonType Interactive -RunLevel Limited',
        'Register-ScheduledTask -TaskName %s -Action $a -Trigger $t1,$t2 -Settings $s -Principal $p -Force | Out-Null' % q(TASK)])
def unregister(): ps("Get-ScheduledTask -TaskName '%s' -ErrorAction SilentlyContinue | Unregister-ScheduledTask -Confirm:$false" % TASK)
def register(c): ps(task_script(c)) if c['auto'] and c['days'] else unregister()

OLD_TASK = '교사방 사진 저장'
def old_task(): return 'yes' in ps("$t = Get-ScheduledTask -TaskName '%s' -ErrorAction SilentlyContinue; if ($t -and $t.State -ne 'Disabled') { 'yes' }" % OLD_TASK)

# ---------------------------------------------------------------- 설치와 제거
INSTALL = os.path.join(os.environ.get('LOCALAPPDATA', os.path.expanduser('~')), 'Programs', 'KakaoPhotoSorter')
EXE = os.path.join(INSTALL, 'KakaoPhotoSorter.exe'); REG = r'Software\Microsoft\Windows\CurrentVersion\Uninstall\KakaoPhotoSorter'
def installed_here(): return not getattr(sys, 'frozen', False) or os.path.normcase(sys.executable) == os.path.normcase(EXE)
def install():
    import shutil, winreg
    os.makedirs(INSTALL, exist_ok=True); shutil.copyfile(sys.executable, EXE + '.new'); os.replace(EXE + '.new', EXE)
    ps("$w = New-Object -ComObject WScript.Shell; foreach ($d in 'Desktop','Programs') { $f = [Environment]::GetFolderPath($d); $k = Join-Path $f 'KakaoPhotoSorter_tmp.lnk'; $l = $w.CreateShortcut($k); $l.TargetPath = '%s'; $l.WorkingDirectory = '%s'; $l.Save(); Move-Item -LiteralPath $k (Join-Path $f '%s.lnk') -Force }" % (EXE.replace("'", "''"), INSTALL.replace("'", "''"), NAME))   # 바로 가기는 영문 이름으로 만든 뒤 한글로 바꿈
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG) as k:
        for n, v in (('DisplayName', NAME), ('DisplayVersion', VERSION), ('DisplayIcon', EXE), ('InstallLocation', INSTALL), ('UninstallString', '"%s" --uninstall' % EXE)): winreg.SetValueEx(k, n, 0, winreg.REG_SZ, v)
        for n in ('NoModify', 'NoRepair'): winreg.SetValueEx(k, n, 0, winreg.REG_DWORD, 1)
def setup():
    w = root(); w.withdraw()
    if not messagebox.askokcancel(NAME, '%s %s 을(를) 설치합니다.\n\n바탕 화면과 시작 메뉴에 바로 가기를 만듭니다. 이미 설치되어 있으면 새 것으로 바꾸고, 설정과 기록은 그대로 둡니다.' % (NAME, VERSION)): return
    try: install()
    except PermissionError: messagebox.showerror(NAME, '프로그램이 실행 중입니다. 닫은 뒤 다시 설치해 주세요.'); return
    except Exception as x: core.log('설치 실패: ' + traceback.format_exc()); messagebox.showerror(NAME, '설치하지 못했습니다.\n\n%s' % x); return
    w.destroy(); os.startfile(EXE)
def quiet_update():
    """업데이트용 조용한 설치. 앞 프로그램이 닫힐 때까지 기다렸다가 바꾸고 다시 엶"""
    import time
    for i in range(90):
        try: install(); break
        except PermissionError:
            if i == 89: w = root(); w.withdraw(); messagebox.showerror(NAME, '프로그램이 실행 중이라 업데이트하지 못했습니다. 잠시 뒤 다시 시도해 주세요.'); return
            time.sleep(1)
    core.log('업데이트: ' + VERSION)
    subprocess.Popen([EXE], close_fds=True, env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT='1'), creationflags=getattr(subprocess, 'DETACHED_PROCESS', 0))
def uninstall():
    import winreg
    w = root(); w.withdraw()
    if not messagebox.askokcancel(NAME, '프로그램을 제거합니다.\n\n자동 실행도 함께 지웁니다. 저장한 사진과 대화 기록, 설정은 지우지 않습니다.'): return
    unregister()
    ps("foreach ($d in 'Desktop','Programs') { $f = Join-Path ([Environment]::GetFolderPath($d)) '%s.lnk'; if (Test-Path $f) { Remove-Item $f } }" % NAME)
    try: winreg.DeleteKey(winreg.HKEY_CURRENT_USER, REG)
    except FileNotFoundError: pass
    messagebox.showinfo(NAME, '제거했습니다.\n\n남아 있는 자료: %s\n설정과 기록: %s' % (core.CONF['keep'], core.HOME))
    # 실행 중인 자기 자신은 지울 수 없어, 끝난 뒤 이 프로그램 파일과 (비어 있으면) 폴더만 지움
    subprocess.Popen('cmd /c ping -n 4 127.0.0.1 >nul & del /q "%s" & rmdir "%s"' % (EXE, INSTALL), creationflags=NOWIN, cwd=os.path.expanduser('~'))
def selftest(out):
    """만들기 점검: 부품이 모두 들어 있는지, 엔진 문법이 맞는지"""
    from PIL import Image, ImageTk, ImageOps
    w = root(); w.withdraw(); ImageTk.PhotoImage(Image.new('RGB', (4, 4))); core.parse('1-6(2교시) 시험 수업')
    n = ps("$e=$null;$t=$null;[void][Management.Automation.Language.Parser]::ParseFile('%s',[ref]$t,[ref]$e); $e.Count; $e | ForEach-Object { $_.Message }" % os.path.join(HERE, 'engine.ps1').replace("'", "''")).strip()
    open(out, 'w', encoding='utf-8').write('OK' if n == '0' else '엔진 문법 오류: ' + n)

# ---------------------------------------------------------------- 화면 공통
def root():
    try:
        import ctypes; ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception: pass
    w = tk.Tk(); w.configure(bg=BG); w.K = max(1.0, w.winfo_fpixels('1i') / 96)
    st = ttk.Style(w)
    try: st.theme_use('vista')
    except tk.TclError: st.theme_use('clam')
    st.configure('.', font=(F, 10)); st.configure('TFrame', background=BG); st.configure('TLabel', background=BG, foreground=INK)
    st.configure('TCheckbutton', background=BG, foreground=INK); st.configure('Big.TButton', font=(F, 11, 'bold'), padding=(14, 8)); st.configure('TButton', padding=(10, 5))
    return w
def size(w, a, b, k=None):
    k = k or w.winfo_toplevel().K if hasattr(w, 'K') else k
    W, H = min(int(a * k), w.winfo_screenwidth() - 60), min(int(b * k), w.winfo_screenheight() - 120)
    w.geometry('%dx%d+%d+%d' % (W, H, (w.winfo_screenwidth() - W) // 2, max(20, (w.winfo_screenheight() - H) // 3)))
def label(p, t, s=10, c=INK, b=False, **k): return tk.Label(p, text=t, font=(F, s, 'bold' if b else 'normal'), fg=c, bg=BG, justify='left', anchor='w', **k)
def modal(w):
    t = tk.Toplevel(w); t.withdraw(); t.configure(bg=BG); t.K = w.K; t.transient(w); return t
def popup(t): t.deiconify(); t.wait_visibility(); t.grab_set(); t.focus_set()

# ---------------------------------------------------------------- 사진 이름 정하기
def name_window(w, items=None, blank=False):
    """하루치를 한 화면에 모아 보여 주고, 비슷한 것끼리 미리 골라 둠. 고른 묶음에 이름을 한 번만 붙이면 됨"""
    from PIL import Image, ImageOps, ImageTk
    SEL, SELB = '#e8f1fc', BLUE
    Q = core.waiting(True) if items is None else items
    if not Q: messagebox.showinfo(NAME, '이름이 필요한 사진이 없습니다.', parent=w); return
    t = modal(w); t.title('사진 이름 정하기'); K = t.K; size(t, 980, 780, K); t.minsize(int(820 * K), int(560 * K)); px = lambda n: int(n * K)
    st = dict(items=list(Q), later=set(), day='', busy=False, auto='', draw=0); on = {}; cards = {}; pics = {}
    top = tk.Frame(t, bg=BG); top.pack(fill='x', padx=px(24), pady=(px(16), px(4)))
    hd = label(top, '', 15, b=True); hd.pack(side='left'); left = label(top, '', 10, SUB); left.pack(side='right')
    label(t, '같은 활동으로 보이는 것을 미리 골라 두었습니다. 카드를 눌러 넣거나 뺀 뒤 이름을 한 번만 적으면 됩니다. 사진을 두 번 누르면 크게 보입니다.', 10, SUB, wraplength=px(920)).pack(fill='x', padx=px(24), pady=(0, px(8)))
    foot = tk.Frame(t, bg=BG); foot.pack(side='bottom', fill='x', padx=px(24), pady=(px(8), px(16)))
    mid = tk.Frame(t, bg=BG, highlightthickness=1, highlightbackground=LINE); mid.pack(fill='both', expand=True, padx=px(24))
    cv = tk.Canvas(mid, bg='#f6f8fa', highlightthickness=0); sb = ttk.Scrollbar(mid, command=cv.yview); cv.configure(yscrollcommand=sb.set); sb.pack(side='right', fill='y'); cv.pack(side='left', fill='both', expand=True)
    grid = tk.Frame(cv, bg='#f6f8fa'); win = cv.create_window(0, 0, window=grid, anchor='nw')
    grid.bind('<Configure>', lambda _: cv.configure(scrollregion=cv.bbox('all')))
    cv.bind('<Configure>', lambda ev: (cv.itemconfigure(win, width=ev.width), place()))
    def wheel(ev):
        if grid.winfo_reqheight() > cv.winfo_height(): cv.yview_scroll((-1 if ev.delta > 0 or ev.num == 4 else 1) * 2, 'units')
    for x in ('<MouseWheel>', '<Button-4>', '<Button-5>'): t.bind(x, wheel)
    # 아래: 이름, 후보, 버튼
    r0 = tk.Frame(foot, bg=BG); r0.pack(fill='x'); cnt = label(r0, '', 11, b=True); cnt.pack(side='left')
    ttk.Button(r0, text='모두 빼기', command=lambda: pick([])).pack(side='right'); ttk.Button(r0, text='모두 고르기', command=lambda: pick(cards)).pack(side='right', padx=px(6))
    v = tk.StringVar(); e = ttk.Entry(foot, textvariable=v, font=(F, 13)); e.pack(fill='x', ipady=3, pady=(px(6), 0))
    pv = label(foot, '', 10, BLUE); pv.pack(fill='x', pady=(px(3), px(4))); cf = tk.Frame(foot, bg=BG); cf.pack(fill='x')
    b = tk.Frame(foot, bg=BG); b.pack(fill='x', pady=(px(10), 0))
    go = ttk.Button(b, text='', style='Big.TButton', command=lambda: ok()); go.pack(side='right')
    bl = ttk.Button(b, text='이 날은 나중에', command=lambda: later()); bl.pack(side='right', padx=px(8))
    bn = ttk.Button(b, text='고른 것은 활동 사진 아님', command=lambda: no()); bn.pack(side='left')
    today = lambda: [r for r in st['items'] if r['key'][:8] == st['day']]
    picked = lambda: [r for r in today() if on.get(r['key'])]
    def prev(*_):
        n = core.clean(ime.text(e) if ime.composing(e) else v.get()); d = st['day']
        pv.config(text='만들 폴더: ' + core.folder(d, n) if n else '이름을 넣으면 폴더 이름이 여기에 보입니다.')
    def paint(k):
        c = cards[k]; y = on.get(k); bg = SEL if y else '#ffffff'
        c.box.config(bg=bg, highlightbackground=SELB if y else LINE, highlightcolor=SELB if y else LINE)
        for x in c.parts: x.config(bg=bg)
        c.mark.config(text='✔' if y else '', bg=SELB if y else '#ffffff')
    def chosen():
        """고른 것이 바뀐 뒤: 버튼 글, 후보, 미리 채울 이름"""
        P = picked(); n = len(P); cnt.config(text='%d묶음을 골랐습니다. 활동 이름을 적어 주세요.' % n if n else '이름을 붙일 카드를 골라 주세요.')
        go.config(text='고른 %d묶음 정리' % n, state='normal' if n and not st['busy'] else 'disabled'); bn.config(state='normal' if n and not st['busy'] else 'disabled')
        for x in cf.winfo_children(): x.destroy()
        x0 = 0
        for s, why in core.names_for(P)[:6]:
            q = ttk.Button(cf, text=s, command=lambda s=s: (ime.commit(e), v.set(s), e.icursor('end'), e.focus_set())); x0 += q.winfo_reqwidth() + px(6)
            if x0 > px(920): q.destroy(); break
            q.pack(side='left', padx=(0, px(6)))
        g = core.name_guess(P)
        if v.get() == st['auto'] and not ime.composing(e): st['auto'] = g; v.set(g); e.icursor('end')      # 직접 적은 이름은 바꾸지 않음
        prev()
    def pick(keys):
        keys = set(keys)
        for k in cards: on[k] = k in keys; paint(k)
        chosen()
    def flip(k):
        if st['busy']: return
        on[k] = not on.get(k); paint(k); chosen()
    def place():
        n = max(1, cv.winfo_width() // px(300))
        for i in range(8): grid.columnconfigure(i, weight=1 if i < n else 0, uniform='c' if i < n else '')
        for i, c in enumerate(cards.values()): c.box.grid(row=i // n, column=i % n, sticky='nsew', padx=px(5), pady=px(5))
    def card(r):
        k = r['key']; c = tk.Frame(grid, bg=BG, highlightthickness=2, highlightbackground=LINE, cursor='hand2'); o = type('Card', (), {})(); o.box = c; o.parts = []
        def part(x): o.parts.append(x); x.bind('<Button-1>', lambda _: flip(k)); return x
        c.bind('<Button-1>', lambda _: flip(k))
        h = part(tk.Frame(c, bg=BG)); h.pack(fill='x', padx=px(8), pady=(px(7), px(4)))
        o.mark = tk.Label(h, text='', width=2, font=(F, 9, 'bold'), fg='#ffffff', bg='#ffffff', relief='solid', bd=1); o.mark.pack(side='left'); o.mark.bind('<Button-1>', lambda _: flip(k))
        part(label(h, '%s  %s  %s' % ('%02d:%02d' % divmod(r['t'], 60) if r.get('t') is not None else '시각 모름', core.person(r['who']), core.amount(r['files'])), 10, b=True)).pack(side='left', padx=px(7))
        g = part(tk.Frame(c, bg=BG)); g.pack(fill='x', padx=px(8)); o.pics = []
        for f in r['files'][:3]:
            if core.is_video(f): ttk.Button(g, text='▶ 동영상\n%.0f MB' % (os.path.getsize(f) / 1048576 if os.path.exists(f) else 0), command=lambda f=f: os.startfile(f)).pack(side='left', padx=(0, px(4)), ipady=px(12)); continue
            s = part(tk.Frame(g, bg=BG, width=px(82), height=px(66))); s.pack_propagate(False); s.pack(side='left', padx=(0, px(4))); q = part(tk.Label(s, bg=BG)); q.pack(expand=True); q.bind('<Double-Button-1>', lambda _, f=f: os.startfile(f)); o.pics.append((q, f))
        if len(r['files']) > 3: part(label(g, '+%d' % (len(r['files']) - 3), 10, SUB)).pack(side='left')
        part(label(c, (re.sub(r'\s+', ' ', r['cap'])[:70] or '설명 없음'), 9, SUB, wraplength=px(270))).pack(fill='x', padx=px(8), pady=(px(4), px(8)))
        return o
    def load(n, todo):
        """사진은 화면이 멈추지 않게 한 장씩 불러옴"""
        if n != st['draw'] or not todo or not t.winfo_exists(): return
        q, f = todo.pop(0)
        try:
            if f not in pics:
                im = Image.new('RGB', (400, 300), '#cccccc') if blank else Image.open(f); im.draft('RGB', (px(164), px(132))); im = ImageOps.exif_transpose(im).convert('RGB'); im.thumbnail((px(82), px(66))); pics[f] = ImageTk.PhotoImage(im)
            q.config(image=pics[f])
        except Exception: q.config(text='열 수 없음', font=(F, 8), fg=SUB)
        t.after(1, lambda: load(n, todo))
    def show():
        """아직 이름이 필요한 가장 이른 날을 보여 줌"""
        days = sorted({r['key'][:8] for r in st['items']} - st['later'])
        if not days: t.destroy(); return
        d = days[0]; st.update(day=d, auto='', draw=st['draw'] + 1); v.set('')
        for x in grid.winfo_children(): x.destroy()
        cards.clear(); on.clear(); G = core.similar(today())
        for g in G:
            for r in g: cards[r['key']] = card(r)
        hd.config(text='%d월 %d일   이름이 필요한 사진 %d묶음' % (int(d[4:6]), int(d[6:8]), len(cards))); left.config(text='이 날을 마치면 %d일 남습니다' % (len(days) - 1) if len(days) > 1 else '마지막 날입니다')
        place(); cv.yview_moveto(0); pick([r['key'] for r in G[0]]); e.focus_set()
        load(st['draw'], [x for c in cards.values() for x in c.pics])
    def work(job, text):
        """뒤에서 정리하고, 끝나면 남은 것을 다시 보여 줌"""
        st['busy'] = True; chosen(); bl.config(state='disabled'); e.config(state='disabled'); cnt.config(text=text)
        def done(res, err, late):
            if not t.winfo_exists(): return
            st['busy'] = False; bl.config(state='normal'); e.config(state='normal')
            if res is not None: st['items'] = res
            if err: messagebox.showerror('정리하지 못했습니다', str(err), parent=t)
            if late: messagebox.showinfo(NAME, '%d묶음은 그 사이 다른 창이나 자동 실행에서 이미 처리되어 그대로 두었습니다.' % len(late), parent=t)
            show()
        def run(send):
            bad = None; late = []
            try: late = job(send)
            except Exception as x: core.log('오류: %s' % x); bad = x
            return core.waiting(True), bad, late
        background(t, run, lambda r, err: done(r[0] if r else None, err or (r and r[1]), r[2] if r else []), lambda i: cnt.config(text='%s (%d번째)' % (text, i + 1)))
    def settle():
        """조합 중인 글자를 끝맺음. 끝맺는 사이 단추가 또 눌리면(두 번 누르기) 한 번만 받음"""
        if st['busy'] or st.get('settling'): return False
        st['settling'] = True
        try: ime.commit(e)
        finally: st['settling'] = False
        return bool(t.winfo_exists())
    def ok():
        if not settle(): return
        P = [r['key'] for r in picked()]; n = v.get()
        if not P: messagebox.showwarning(NAME, '이름을 붙일 카드를 골라 주세요.', parent=t); return
        if not core.clean(n): messagebox.showwarning(NAME, '활동 이름을 넣어 주세요.', parent=t); return
        work(lambda send: core.decide_many(P, n, send), '%d묶음을 정리하는 중입니다' % len(P))
    def no():
        P = [r['key'] for r in picked()]
        if st['busy'] or not P: return
        if len(P) > 1 and not messagebox.askyesno(NAME, '고른 %d묶음을 정리하지 않고 목록에서 뺄까요?' % len(P), parent=t): return
        if settle(): work(lambda send: core.skip_many(P), '목록에서 빼는 중입니다')
    def later():
        if settle(): st['later'].add(st['day']); show()
    def shut():
        if st['busy']: messagebox.showinfo(NAME, '정리하는 중입니다. 끝난 뒤 닫아 주세요.', parent=t)
        else: t.destroy()
    t.protocol('WM_DELETE_WINDOW', shut); v.trace_add('write', prev); ime.watch(e, prev); e.bind('<Return>', lambda _: ok()); t.ui = dict(ok=ok, entry=e, var=v, on=on, flip=flip, st=st)
    show(); popup(t); w.wait_window(t)

# ---------------------------------------------------------------- 설정
def settings_window(w, first=False):
    c = dict(core.CONF); t = modal(w); t.title('처음 설정' if first else '설정'); K = t.K; size(t, 700, 740, K); done = [False]
    m = tk.Frame(t, bg=BG); m.pack(fill='both', expand=True, padx=int(26 * K), pady=int(20 * K))
    foot = tk.Frame(m, bg=BG); foot.pack(side='bottom', fill='x', pady=(14, 0))
    def head(x, y=''):
        label(m, x, 11, b=True).pack(fill='x', pady=(12, 2))
        if y: label(m, y, 9, SUB, wraplength=int(640 * K)).pack(fill='x', pady=(0, 4))
    head('1. 사진을 가져올 채팅방', '카카오톡 PC판에 보이는 이름 그대로 넣습니다. 여러 개를 넣을 수 있고, 해가 바뀌면 여기서 고치면 됩니다.')
    rf = tk.Frame(m, bg=BG); rf.pack(fill='x'); lb = tk.Listbox(rf, height=4, font=(F, 11), relief='solid', bd=1, highlightthickness=0); lb.pack(side='left', fill='x', expand=True)
    for r in c['rooms']: lb.insert('end', r)
    bf = tk.Frame(rf, bg=BG); bf.pack(side='left', padx=(10, 0), anchor='n')
    def add(n):
        n = n.strip()
        if '|' in n: messagebox.showwarning(NAME, '이름에 | 가 들어간 방은 쓸 수 없습니다.', parent=t); return
        if n and n not in lb.get(0, 'end'): lb.insert('end', n)
    nf = tk.Frame(m, bg=BG); nf.pack(fill='x', pady=(6, 0)); nv = tk.StringVar(); ne = ttk.Entry(nf, textvariable=nv, font=(F, 11)); ne.pack(side='left', fill='x', expand=True); ime.watch(ne)
    addn = lambda *_: (ime.commit(ne), add(nv.get()), nv.set('')); ttk.Button(nf, text='직접 추가', command=addn).pack(side='left', padx=(10, 0)); ne.bind('<Return>', addn)
    ttk.Button(bf, text='카톡에서 고르기', command=lambda: pick_rooms(t, add)).pack(fill='x'); ttk.Button(bf, text='빼기', command=lambda: [lb.delete(i) for i in reversed(lb.curselection())]).pack(fill='x', pady=(6, 0))
    paths = []
    def path(title, hint, key):
        head(title, hint); f = tk.Frame(m, bg=BG); f.pack(fill='x'); v = tk.StringVar(value=c[key]); pe = ttk.Entry(f, textvariable=v, font=(F, 10)); pe.pack(side='left', fill='x', expand=True); ime.watch(pe); paths.append(pe)
        def go():
            d = filedialog.askdirectory(parent=t, title=title[3:], initialdir=v.get() if os.path.isdir(v.get()) else None)
            if d: v.set(os.path.normpath(d))
        ttk.Button(f, text='찾아보기', command=go).pack(side='left', padx=(10, 0)); return v
    tv = path('2. 활동별로 정리할 폴더', '구글드라이브 데스크톱을 쓰면 그 안의 폴더를 고르세요. 넣은 사진은 드라이브가 자동으로 올립니다. 공유 폴더라면 다른 사람에게도 바로 보입니다.', 'target')
    kv = path('3. 원본을 보관할 폴더', '받은 사진과 대화 기록이 이 컴퓨터에 남습니다. 대화 기록이 들어 있으니 공유 폴더나 드라이브 폴더는 고르지 마세요.', 'keep')
    head('4. 자동 실행', '그 시각에 컴퓨터가 켜져 있고 카카오톡에 로그인되어 있어야 합니다. 못 했으면 다음에 화면 잠금을 풀 때 다시 합니다.')
    af = tk.Frame(m, bg=BG); af.pack(fill='x'); av = tk.BooleanVar(value=c['auto']); ttk.Checkbutton(af, text='자동 실행', variable=av).pack(side='left')
    dv = [tk.BooleanVar(value=i in c['days']) for i in range(7)]
    for i, x in enumerate(DAYS): ttk.Checkbutton(af, text=x, variable=dv[i]).pack(side='left', padx=(12 if i == 0 else 4, 0))
    h, mi = c['time'].split(':'); hv, mv = tk.StringVar(value=h), tk.StringVar(value=mi)
    label(af, '   시각').pack(side='left'); ttk.Spinbox(af, from_=0, to=23, width=3, format='%02.0f', textvariable=hv).pack(side='left', padx=4); label(af, ':').pack(side='left'); ttk.Spinbox(af, from_=0, to=59, width=3, format='%02.0f', textvariable=mv).pack(side='left', padx=4)
    vv = tk.BooleanVar(value=c['video']); ttk.Checkbutton(m, text='동영상도 받기 (용량이 커서 시간과 드라이브 공간을 더 씁니다)', variable=vv).pack(anchor='w', pady=(10, 0))
    label(m, '실행하면 채팅방이 잠깐 열려 안 읽은 메시지가 읽음으로 바뀝니다. 메시지를 보내거나 지우지는 않습니다.', 9, SUB, wraplength=int(640 * K)).pack(fill='x', pady=(12, 0))
    def ok():
        for x in (ne, *paths): ime.commit(x)              # 어느 칸에서 조합 중이었든 마지막 글자까지 넣은 뒤에 읽음
        n = dict(c, rooms=list(lb.get(0, 'end')), target=tv.get().strip(), keep=kv.get().strip(), auto=av.get(), video=vv.get(), days=[i for i in range(7) if dv[i].get()])
        if nv.get().strip(): add(nv.get()); n['rooms'] = list(lb.get(0, 'end'))
        e = check(n, hv.get(), mv.get())
        if e: messagebox.showwarning(NAME, e, parent=t); return
        n['time'] = '%02d:%02d' % (int(hv.get()), int(mv.get()))
        os.makedirs(n['keep'], exist_ok=True); core.save_settings(n)
        try: register(n)
        except Exception as x: core.log('예약 등록 실패: %s' % x); messagebox.showerror(NAME, '설정은 저장했지만 자동 실행을 등록하지 못했습니다.\n\n%s' % x, parent=t)
        try:
            if n['auto'] and old_task() and messagebox.askyesno(NAME, '전에 만든 자동 저장(교사방 사진 저장)이 켜져 있습니다.\n둘 다 켜 두면 같은 시각에 겹칩니다. 예전 것을 끌까요?', parent=t): ps("Disable-ScheduledTask -TaskName '%s' | Out-Null" % OLD_TASK)
        except Exception as x: core.log('예전 예약을 끄지 못함: %s' % x)
        done[0] = True; t.destroy()
    ttk.Button(foot, text='저장', style='Big.TButton', command=ok).pack(side='right'); ttk.Button(foot, text='취소', command=t.destroy).pack(side='right', padx=8)
    popup(t); w.wait_window(t); return done[0]

def check(n, h, m):
    """설정 점검. 문제가 있으면 안내 글"""
    inside = lambda a, b: (os.path.normcase(os.path.abspath(a)) + os.sep).startswith(os.path.normcase(os.path.abspath(b)) + os.sep)
    if not n['rooms']: return '채팅방을 하나 이상 넣어 주세요.'
    if not n['target'] or not os.path.isdir(n['target']): return '정리할 폴더를 골라 주세요. 구글드라이브 폴더라면 드라이브가 켜져 있어야 보입니다.'
    if not n['keep'] or not os.path.isabs(n['keep']): return '원본을 보관할 폴더를 골라 주세요.'
    if inside(n['keep'], n['target']) or inside(n['target'], n['keep']): return '정리할 폴더와 보관할 폴더는 서로 다른 곳이어야 합니다.'
    if re.search(r'[\\/](내 드라이브|My Drive|공유 드라이브|Shared drives)([\\/]|$)', n['keep']): return '보관할 폴더에는 대화 기록이 들어갑니다. 드라이브가 아닌 이 컴퓨터의 폴더를 골라 주세요.'
    if n['auto'] and not n['days']: return '자동 실행할 요일을 골라 주세요.'
    if not (h.isdigit() and m.isdigit() and int(h) < 24 and int(m) < 60): return '시각을 확인해 주세요.'

def pick_rooms(w, add):
    t = modal(w); t.title('카톡에서 고르기'); size(t, 460, 520, t.K); msg = label(t, '카카오톡 채팅 목록을 읽는 중입니다. 잠시만 기다려 주세요.', 10, SUB); msg.pack(fill='x', padx=20, pady=(16, 8))
    b = tk.Frame(t, bg=BG); b.pack(side='bottom', fill='x', padx=20, pady=14)
    lb = tk.Listbox(t, selectmode='multiple', font=(F, 11), relief='solid', bd=1, highlightthickness=0); lb.pack(fill='both', expand=True, padx=20); q = queue.Queue(); N = []
    def work():
        try: q.put(('end', *engine('-ListRooms', on=lambda l: q.put(('line', l)))))
        except Exception as x: q.put(('end', 1, ['오류: %s' % x]))
    def poll():
        if not t.winfo_exists(): return
        while not q.empty():
            x = q.get()
            if x[0] == 'line' and x[1].startswith('ROOM\t'): _, kind, n = x[1].split('\t', 2); N.append(n); lb.insert('end', '%s   (%s)' % (n, kind))
            elif x[0] == 'end':
                if x[1] and not N: msg.config(text='목록을 읽지 못했습니다. 이름을 직접 넣어 주세요.\n' + re.sub(r'^\S+ \S+ ', '', x[2][-1] if x[2] else ''), fg=RED)
                else: msg.config(text='가져올 채팅방을 고르세요. 여러 개를 고를 수 있습니다.')
                return
        t.after(200, poll)
    ttk.Button(b, text='추가', style='Big.TButton', command=lambda: ([add(N[i]) for i in lb.curselection()], t.destroy())).pack(side='right'); ttk.Button(b, text='취소', command=t.destroy).pack(side='right', padx=8)
    threading.Thread(target=work, daemon=True).start(); poll(); popup(t); w.wait_window(t); w.grab_set()

# ---------------------------------------------------------------- 업데이트
SKIP = os.path.join(core.HOME, 'skip_version.txt')
def background(w, work, done, tick=None):
    """work(send) 를 뒤에서 돌리고 끝나면 done(결과, 오류). send 로 보낸 값은 tick 이 받음"""
    q = queue.Queue()
    def run():
        try: q.put(('end', work(lambda x: q.put(('tick', x))), None))
        except Exception as x: q.put(('end', None, x))
    def poll():
        while not q.empty():
            x = q.get()
            if x[0] == 'tick': tick and tick(x[1])
            else: done(x[1], x[2]); return
        w.after(150, poll)
    threading.Thread(target=run, daemon=True).start(); poll()
def check_update(w, manual=False, found=lambda v: None, busy=lambda: False):
    def done(info, err):
        if err:
            if manual: messagebox.showwarning(NAME, '업데이트를 확인하지 못했습니다. 인터넷 연결을 확인해 주세요.\n\n(%s)' % err, parent=w)
            return
        if not info:
            if manual: messagebox.showinfo(NAME, '지금 최신 버전(%s)을 쓰고 있습니다.' % VERSION, parent=w)
            return
        found(info['version'])
        # 켤 때 하는 확인은 같은 버전을 한 번만 안내. '나중에'를 누르면 다음 새 버전까지 조용히 있음
        try: skipped = open(SKIP, encoding='utf-8').read().strip()
        except FileNotFoundError: skipped = ''
        if not manual and (skipped == info['version'] or w.grab_current() or busy()): return
        if update_window(w, info): download_update(w, info, busy)
        else: open(SKIP, 'w', encoding='utf-8').write(info['version'])
    background(w, lambda send: update.check(VERSION), done)
def update_window(w, info):
    t = modal(w); t.title('새 버전이 있습니다'); K = t.K; size(t, 500, 420, K); yes = []
    m = tk.Frame(t, bg=BG); m.pack(fill='both', expand=True, padx=int(22 * K), pady=int(18 * K)); b = tk.Frame(m, bg=BG); b.pack(side='bottom', fill='x', pady=(12, 0))
    label(m, '%s %s 버전이 나왔습니다' % (NAME, info['version']), 13, b=True, wraplength=int(450 * K)).pack(fill='x')
    label(m, '지금 버전은 %s입니다.' % VERSION + (' 그 사이 %d번 바뀌어 모두 보여 드립니다.' % info['versions'] if info['versions'] > 1 else ''), 10, SUB, wraplength=int(450 * K)).pack(fill='x', pady=(4, 10))
    label(m, "설치가 끝나면 프로그램이 다시 열립니다. '나중에'를 누르면 이 버전은 다시 알리지 않으며, 주 화면의 '업데이트 확인'으로 언제든 설치할 수 있습니다.", 9, SUB, wraplength=int(450 * K)).pack(side='bottom', fill='x', pady=(10, 0))
    x = tk.Text(m, height=8, font=(F, 10), relief='solid', bd=1, fg=INK, bg='#fafbfc', wrap='word', highlightthickness=0, padx=10, pady=8, spacing3=3); x.insert('1.0', re.sub(r'(?m)^[-*] ', '• ', info['notes'])); x.config(state='disabled'); x.pack(fill='both', expand=True)
    ttk.Button(b, text='지금 업데이트', style='Big.TButton', command=lambda: (yes.append(1), t.destroy())).pack(side='right'); ttk.Button(b, text='나중에', command=t.destroy).pack(side='right', padx=8)
    popup(t); w.wait_window(t); return bool(yes)
def download_update(w, info, busy=lambda: False):
    if busy(): messagebox.showinfo(NAME, '사진을 저장하는 중입니다. 끝난 뒤 다시 눌러 주세요.', parent=w); return
    t = modal(w); t.title(NAME); K = t.K; size(t, 400, 150, K); stop = []
    l = label(t, '새 버전을 내려받는 중입니다', 10); l.pack(fill='x', padx=int(22 * K), pady=(int(20 * K), 8)); p = ttk.Progressbar(t, maximum=1000); p.pack(fill='x', padx=int(22 * K)); ttk.Button(t, text='취소', command=lambda: stop.append(1)).pack(pady=12); t.protocol('WM_DELETE_WINDOW', lambda: stop.append(1))
    def tick(x): p.config(value=x[0] / x[1] * 1000 if x[1] else 0); l.config(text='새 버전을 내려받는 중입니다  %.1f / %.1f MB' % (x[0] / 1048576, x[1] / 1048576))
    def done(path, err):
        t.destroy()
        if err:
            if not stop: messagebox.showwarning(NAME, '내려받지 못했습니다: %s' % err, parent=w)
            return
        try: update.run_installer(path)
        except Exception as x: messagebox.showwarning(NAME, '설치 파일을 실행하지 못했습니다: %s' % x, parent=w); return
        w.destroy()
    popup(t); background(w, lambda send: update.download(info, lambda d, n: send((d, n)), lambda: bool(stop)), done, tick)

# ---------------------------------------------------------------- 주 화면
def next_run():
    if not core.CONF['auto']: return '자동 실행 꺼짐'
    now = dt.datetime.now(); h, m = map(int, core.CONF['time'].split(':'))
    for i in range(8):
        d = (now + dt.timedelta(days=i)).replace(hour=h, minute=m, second=0, microsecond=0)
        if d > now and d.weekday() in core.CONF['days']: return '%d월 %d일(%s) %s' % (d.month, d.day, DAYS[d.weekday()], core.CONF['time'])
    return '-'
def last_run():
    r = core.state().get('rooms', {}); v = [r[n] for n in core.CONF['rooms'] if r.get(n)]
    if not v: return '아직 없음'
    d = dt.datetime.fromisoformat(min(v)); return '%d월 %d일 %02d:%02d' % (d.month, d.day, d.hour, d.minute) + ('' if len(v) == len(core.CONF['rooms']) else '  (일부 방은 아직)')

def main_window(w, open_names=False):
    w.title(NAME); K = w.K; size(w, 680, 580, K); w.minsize(int(640 * K), int(500 * K))
    m = tk.Frame(w, bg=BG); m.pack(fill='both', expand=True, padx=int(26 * K), pady=int(22 * K))
    top = tk.Frame(m, bg=BG); top.pack(fill='x'); label(top, NAME, 17, b=True).pack(side='left')
    ub = ttk.Button(top, text='업데이트 확인'); ub.pack(side='right'); vl = label(top, '버전 ' + VERSION, 9, SUB); vl.pack(side='right', padx=10); busy = []
    found = lambda v: vl.config(text='버전 %s → %s 있음' % (VERSION, v), fg=BLUE); ub.config(command=lambda: check_update(w, True, found, lambda: bool(busy)))
    info = tk.Frame(m, bg=BG); info.pack(fill='x', pady=(14, 10)); info.columnconfigure(1, weight=1); V = {}
    for i, x in enumerate(('채팅방', '정리 폴더', '최근 저장', '다음 자동 실행')):
        label(info, x, 10, SUB).grid(row=i, column=0, sticky='nw', pady=3, padx=(0, 18)); V[x] = label(info, '', 10, wraplength=int(430 * K)); V[x].grid(row=i, column=1, sticky='w', pady=3)
    row = tk.Frame(m, bg=BG); row.pack(fill='x', pady=(4, 8)); go = ttk.Button(row, text='지금 저장하고 정리', style='Big.TButton'); go.pack(side='left')
    so = ttk.Button(row, text='받은 사진만 정리', style='Big.TButton'); so.pack(side='left', padx=(10, 0))
    nb = ttk.Button(row, text='사진 이름 정하기', style='Big.TButton'); nb.pack(side='left', padx=10)
    label(m, '두 버튼 모두 아무 때나 눌러도 됩니다. "받은 사진만 정리"는 카카오톡을 열지 않습니다.', 9, SUB).pack(fill='x')
    st = label(m, '', 10, SUB, wraplength=int(560 * K)); st.pack(fill='x', pady=(2, 6))
    tx = tk.Text(m, height=8, font=(F, 9), relief='solid', bd=1, fg=SUB, bg='#fafbfc', state='disabled', wrap='word', highlightthickness=0, padx=8, pady=6)
    foot = tk.Frame(m, bg=BG); foot.pack(side='bottom', fill='x', pady=(12, 0)); tx.pack(fill='both', expand=True)
    def refresh():
        V['채팅방'].config(text='\n'.join(core.CONF['rooms']) or '설정해 주세요'); V['정리 폴더'].config(text=core.CONF['target'] or '설정해 주세요'); V['최근 저장'].config(text=last_run()); V['다음 자동 실행'].config(text=next_run())
        try: n = len(core.waiting(True))
        except Exception: n = 0
        nb.config(text='사진 이름 정하기' + (' (%d)' % n if n else ''))
    def put(l):
        tx.config(state='normal'); tx.insert('end', re.sub(r'^\S+ (\d\d:\d\d):\d\d ', r'\1  ', l) + '\n'); tx.see('end'); tx.config(state='disabled')
    q = queue.Queue()
    def start():
        if not core.CONF['rooms'] or not core.CONF['target']: settings_window(w, True); refresh(); return
        launch(SAVING, lambda: collect(core.CONF['rooms'], on=lambda l: q.put(('line', l)), ask=True))
    SAVING = '저장하는 중입니다. 카카오톡 창이 잠깐 열렸다 닫힙니다.'
    def start_sort():
        if not core.CONF['rooms'] or not core.CONF['target']: settings_window(w, True); refresh(); return
        launch('받은 사진을 정리하는 중입니다.', sort_only, names=True)
    def launch(text, job, names=False):
        if busy: return
        busy.append(1); lock(True); st.config(text=text, fg=BLUE); w.after_names = names
        def work():
            try: q.put(('end', job()))
            except Exception as x: core.log(traceback.format_exc()); q.put(('end', [str(x)]))
        threading.Thread(target=work, daemon=True).start(); poll()
    def lock(on):
        for x in (go, so, nb): x.config(state='disabled' if on else 'normal')
    def help_open(room):
        # 프로그램이 방을 못 열 때: 직접 열어 달라고 안내하고, 열리면 이어서 진행
        if not room: st.config(text=SAVING, fg=BLUE); return
        st.config(text="채팅방을 열지 못했습니다. 카카오톡에서 '%s' 방을 두 번 눌러 열어 주세요. 열리면 저절로 이어서 저장합니다. (2분 동안 기다립니다)" % room, fg=RED); w.bell()
    def poll():
        while not q.empty():
            k, x = q.get()
            if k == 'line': help_open(x[5:]) if x.startswith('HELP\t') else put(x)
            else:
                busy.clear(); lock(False); refresh(); s = summary()
                st.config(text=s if not x else report(x) + '\n' + s, fg=INK if not x else RED)
                if w.after_names and core.waiting(True): name_window(w); refresh()
                return
        w.after(200, poll)
    go.config(command=start); so.config(command=start_sort); nb.config(command=lambda: (name_window(w), refresh()))
    def opendir(p): os.startfile(p) if p and os.path.isdir(p) else messagebox.showinfo(NAME, '폴더가 아직 없습니다.', parent=w)
    for t_, f in (('정리 폴더 열기', lambda: opendir(core.CONF['target'])), ('보관 폴더 열기', lambda: opendir(core.CONF['keep'])), ('실행 기록', lambda: opendir(core.HOME))): ttk.Button(foot, text=t_, command=f).pack(side='left', padx=(0, 8))
    ttk.Button(foot, text='설정', command=lambda: (settings_window(w), refresh())).pack(side='right')
    refresh(); w.refresh = refresh
    def close():
        if busy and not messagebox.askyesno(NAME, '사진을 저장하는 중입니다. 멈추고 닫을까요?\n\n받던 사진은 다음에 이어서 받습니다.', parent=w): return
        for p in list(ENG): p.kill()
        w.destroy()
    w.protocol('WM_DELETE_WINDOW', close)
    if not core.CONF['rooms'] or not core.CONF['target']: w.after(300, lambda: (settings_window(w, True), refresh()))
    elif not open_names: w.after(1200, lambda: check_update(w, False, found, lambda: bool(busy)))
    else: w.after(300, lambda: (name_window(w), refresh()))

def toast(w, text, button, action):
    """오른쪽 아래 작은 알림. 30분 뒤 저절로 닫힘"""
    w.title(NAME); w.attributes('-topmost', True); w.resizable(False, False)
    label(w, text, 11, wraplength=int(380 * w.K)).pack(padx=24, pady=(18, 10)); f = tk.Frame(w, bg=BG); f.pack(pady=(0, 16)); r = []
    ttk.Button(f, text=button, command=lambda: (r.append(1), w.quit())).pack(side='left', padx=6); ttk.Button(f, text='닫기', command=w.quit).pack(side='left', padx=6)
    w.update_idletasks(); w.geometry('+%d+%d' % (w.winfo_screenwidth() - w.winfo_reqwidth() - 30, w.winfo_screenheight() - w.winfo_reqheight() - int(70 * w.K)))
    w.protocol('WM_DELETE_WINDOW', w.quit); w.after(30 * 60 * 1000, w.quit); w.mainloop(); w.destroy()
    if r: action()

def auto():
    rooms, sort = core.due()
    if not rooms and not sort: return
    bad = collect(rooms)
    if bad == ['이미 다른 실행이 진행 중입니다.']: return
    if bad: toast(root(), '카톡 사진 저장에 문제가 있었습니다.\n%s' % bad[0][:160], '열기', lambda: gui()); return
    n = len(core.waiting())
    if n: toast(root(), '이름이 필요한 사진이 %d묶음 있습니다.' % n, '이름 정하기', lambda: gui(True))

def gui(names=False): w = root(); main_window(w, names); w.mainloop()

if __name__ == '__main__':
    a = sys.argv[1:]
    try:
        if a[:1] == ['--selftest']: selftest(a[1])
        elif a == ['--uninstall']: uninstall()
        elif a == ['--update']: quiet_update()
        elif not a and not installed_here(): setup()
        else:
            core.import_old()
            auto() if a == ['--auto'] else gui()
    except Exception:
        core.log('오류: ' + traceback.format_exc()); 
        if a: sys.exit(1)
        raise
