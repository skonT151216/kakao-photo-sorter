# -*- coding: utf-8 -*-
"""카톡 사진 정리 - 단톡방 사진을 저장하고 활동별 폴더로 정리하는 프로그램
  (인자 없음) 주 화면 / --auto 예약 실행 / --uninstall 제거. 설치 폴더 밖에서 열면 설치를 물음"""
import sys, os, re, subprocess, threading, queue, datetime as dt, glob, traceback
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import core, update, ime

NAME = '카톡 사진 정리'; TASK = '카톡 사진 정리'; VERSION = '1.2.1'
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
        if miss: bad.append('받지 못한 사진이나 동영상이 있습니다 (다음 실행 때 다시 확인): ' + ', '.join(miss))   # 다음 날 실행이 전날부터 다시 훑음
    except Exception as x: core.log('오류: %s' % x); bad.append(str(x)); say('오류: %s' % x)
    return bad

def sort_only():
    """카카오톡을 열지 않고 받아 둔 사진만 정리"""
    core.LAST.clear()
    try: core.run(); return list(core.PROBLEMS)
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
    from PIL import Image, ImageOps, ImageTk
    Q = core.waiting(True) if items is None else items
    if not Q: messagebox.showinfo(NAME, '이름이 필요한 사진이 없습니다.', parent=w); return
    t = modal(w); t.title('사진 이름 정하기'); K = t.K; size(t, 880, 700, K)
    body = tk.Frame(t, bg=BG); body.pack(fill='both', expand=True, padx=int(24 * K), pady=int(18 * K)); pos = [0]
    def step(): pos[0] += 1; show()
    def show():
        for c in body.winfo_children(): c.destroy()
        if pos[0] >= len(Q): t.destroy(); return
        r = Q[pos[0]]; k = r['key']; t.imgs = []
        b = tk.Frame(body, bg=BG); b.pack(fill='x', side='bottom', pady=(10, 0))
        label(body, '%d / %d   %d월 %d일 %s   %s   %s' % (pos[0] + 1, len(Q), int(k[4:6]), int(k[6:8]), '%02d:%02d' % divmod(r['t'], 60) if r.get('t') is not None else '시각 모름', core.person(r['who']), core.amount(r['files'])), 14, b=True).pack(fill='x')
        label(body, '채팅방: %s\n올라온 설명: %s' % (r['room'], r['cap'][:160] or '없음'), 10, SUB, wraplength=int(820 * K)).pack(fill='x', pady=(6, 10))
        g = tk.Frame(body, bg=BG); g.pack(fill='x')
        for i, f in enumerate(r['files'][:8]):
            if core.is_video(f):
                ttk.Button(g, text='▶ 동영상 보기\n%.0f MB' % (os.path.getsize(f) / 1048576), command=lambda f=f: os.startfile(f)).grid(row=i // 4, column=i % 4, padx=4, pady=4, ipadx=int(20 * K), ipady=int(24 * K)); continue
            try:
                im = Image.new('RGB', (400, 300), '#cccccc') if blank else Image.open(f)
                im.draft('RGB', (int(400 * K), int(400 * K))); im = ImageOps.exif_transpose(im).convert('RGB'); im.thumbnail((int(195 * K), int(125 * K)))
                ph = ImageTk.PhotoImage(im); t.imgs.append(ph); tk.Label(g, image=ph, bg=BG).grid(row=i // 4, column=i % 4, padx=4, pady=4)
            except Exception: label(g, '(열 수 없음)', 9, SUB).grid(row=i // 4, column=i % 4, padx=4, pady=4)
        if len(r['files']) > 8: label(body, '외 %d장' % (len(r['files']) - 8), 9, SUB).pack(fill='x')
        g0 = core.guess(r); v = tk.StringVar(value=g0)
        label(body, '활동 이름' + ('  (추정한 이름입니다. 맞는지 확인해 주세요)' if g0 else ''), 11, b=True).pack(fill='x', pady=(12, 4))
        e = ttk.Entry(body, textvariable=v, font=(F, 13)); e.pack(fill='x', ipady=3)
        pv = label(body, '', 10, BLUE); pv.pack(fill='x', pady=(4, 6))
        def prev(*_): n = core.clean(ime.text(e)); pv.config(text='만들 폴더: ' + core.folder(k, n) if n else '이름을 넣으면 폴더 이름이 여기에 보입니다.')
        v.trace_add('write', prev); prev(); ime.watch(e, prev)      # 조합 중인 글자도 폴더 이름에 바로 보이게
        if r['cands']:
            label(body, '비슷한 시간대에 올라온 글에서 찾은 후보', 10, SUB).pack(fill='x', pady=(4, 2)); cf = tk.Frame(body, bg=BG); cf.pack(fill='x')
            for i, c in enumerate(r['cands'][:4]):
                ttk.Button(cf, text=c[0], command=lambda c=c: (ime.commit(e), v.set(c[0]), e.icursor('end'))).grid(row=i, column=0, pady=2, sticky='w'); label(cf, c[1], 9, SUB).grid(row=i, column=1, padx=10, sticky='w')
        def ok():
            ime.commit(e)          # 마지막 글자를 조합하던 중에 눌러도 빠지지 않게
            if not core.clean(v.get()): messagebox.showwarning(NAME, '활동 이름을 넣어 주세요.', parent=t); return
            t.config(cursor='watch'); t.update()
            try: core.decide(k, v.get())
            except Exception as x: messagebox.showerror('정리하지 못했습니다', str(x), parent=t); return
            finally: t.config(cursor='')
            step()
        ttk.Button(b, text='이 이름으로 정리', style='Big.TButton', command=ok).pack(side='right')
        ttk.Button(b, text='나중에', command=lambda: (ime.commit(e), step())).pack(side='right', padx=8)
        ttk.Button(b, text='활동 사진 아님', command=lambda: (ime.commit(e), core.skip(k), step())).pack(side='left')
        e.bind('<Return>', lambda _: ok()); e.focus_set(); e.icursor('end')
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
    def path(title, hint, key):
        head(title, hint); f = tk.Frame(m, bg=BG); f.pack(fill='x'); v = tk.StringVar(value=c[key]); pe = ttk.Entry(f, textvariable=v, font=(F, 10)); pe.pack(side='left', fill='x', expand=True); ime.watch(pe)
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
        n = dict(c, rooms=list(lb.get(0, 'end')), target=tv.get().strip(), keep=kv.get().strip(), auto=av.get(), video=vv.get(), days=[i for i in range(7) if dv[i].get()])
        ime.commit(ne)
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
                st.config(text=s if not x else '문제가 있었습니다: ' + ' / '.join(x)[:300] + '\n' + s, fg=INK if not x else RED)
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
