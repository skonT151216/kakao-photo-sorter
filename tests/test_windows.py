"""진짜 윈도우에서 설치·바로 가기·예약·제거·엔진을 확인 (빌드 서버에서만 실행)"""
import os, sys, tempfile, shutil, winreg, time
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import app, core
exe = os.path.abspath(sys.argv[1]); py = sys.executable
sys.executable, sys.frozen = exe, True
assert not app.installed_here(); app.install(); assert os.path.getsize(app.EXE) == os.path.getsize(exe)
out = app.ps("$w = New-Object -ComObject WScript.Shell; foreach ($d in 'Desktop','Programs') { $f = Join-Path ([Environment]::GetFolderPath($d)) '%s.lnk'; $c = Join-Path $env:TEMP 'chk.lnk'; Copy-Item -LiteralPath $f $c -Force; \"$(Test-Path $f) $($w.CreateShortcut($c).TargetPath)\" }" % app.NAME)
print(out); assert out.count('True') == 2 and out.lower().count('kakaophotosorter.exe') == 2
with winreg.OpenKey(winreg.HKEY_CURRENT_USER, app.REG) as k: assert winreg.QueryValueEx(k, 'DisplayName')[0] == app.NAME
print('설치 확인')
sys.executable = app.EXE; assert app.installed_here() and not app.old_task()
c = dict(core.DEFAULT, days=[0, 2, 4], time='12:40'); app.register(c)
q = lambda: app.ps("$t = Get-ScheduledTask -TaskName '%s' -ErrorAction SilentlyContinue; if ($t) { $t.State; $t.Actions[0].Execute; $t.Actions[0].Arguments; $t.Triggers | ForEach-Object { $_.CimClass.CimClassName; $_.StartBoundary; $_.DaysOfWeek } }" % app.TASK)
o = q(); print(o); assert 'Ready' in o and '--auto' in o and 'T12:40:00' in o and 'SessionStateChange' in o and '42' in o
app.register(dict(c, auto=False)); assert not q().strip(); print('예약 등록·해제 확인')
# 카카오톡이 없는 컴퓨터: 멈추지 않고 알아볼 수 있는 안내가 나와야 함
app.HERE = os.path.join(os.path.dirname(os.path.abspath(app.__file__))); d = tempfile.mkdtemp()
core.CONF.update(keep=os.path.join(d, 'keep'), target=d, rooms=['시험방 하나', '시험방 둘'])
t = time.time(); code, lines = app.engine('-Rooms', '시험방 하나|시험방 둘', '-Keep', core.CONF['keep'])
print(code, *lines, sep='\n'); assert code == 1 and sum('카카오톡 PC판을 찾지 못했습니다' in l for l in lines) == 2 and '시험방 둘' in ''.join(lines)
code, lines = app.engine('-ListRooms'); print(code, lines); assert code == 1 and '카카오톡' in lines[-1]
print('엔진 안내 확인 %.0f초' % (time.time() - t))
app.messagebox.askokcancel = lambda *a, **k: True; app.messagebox.showinfo = lambda *a, **k: None
app.uninstall(); time.sleep(8); assert not os.path.exists(app.INSTALL), os.listdir(app.INSTALL)
try: winreg.OpenKey(winreg.HKEY_CURRENT_USER, app.REG); raise SystemExit('레지스트리가 남음')
except FileNotFoundError: pass
print('제거 확인\nOK')
