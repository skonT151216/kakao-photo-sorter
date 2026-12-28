import os, sys, subprocess, time, tempfile
sys.stdout.reconfigure(encoding='utf-8')
eng = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'engine.ps1'); fake = os.path.abspath(sys.argv[1]); bad = 0
def run(*a, **e): return subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', eng, *a], capture_output=True, encoding='utf-8', errors='replace', env=dict(os.environ, **e))
LOG = lambda: open(os.path.join(os.environ['TEMP'], 'fake.log'), encoding='utf-8').read()
if 'find' in sys.argv:
    for args, title, room, want in ((['2'], '위쪽 방', '시험방 하나', 0), (['2'], '앞부분이 같은 다른 방', '시험방 하나 뒤풀이', 0), (['55'], '아래쪽 방', '시험방 하나', 0), (['79'], '맨 끝 방', '시험방 하나', 0), (['55', 'min'], '최소화된 창', '시험방 하나', 0), (['55', 'filter'], '다른 분류로 된 목록', '시험방 하나', 0), (['55'], '없는 방', '없는 방 이름', 1)):
        p = subprocess.Popen([fake, *args]); time.sleep(6); t = time.time()
        try: r = run('-OpenOnly', '-Rooms', room, '-Keep', tempfile.mkdtemp())
        finally: p.kill(); p.wait()
        ok = r.returncode == want; bad += not ok; print('통과' if ok else '실패', title, '%.0f초' % (time.time() - t)); print('   ', (r.stdout + r.stderr).strip().replace('\n', '\n    '))
        if not ok: print('    가짜 창:', open(os.path.join(os.environ['TEMP'], 'fake.log'), encoding='utf-8').read()[:900])
    p = subprocess.Popen([fake, '55']); time.sleep(6); r = run('-ListRooms'); p.kill(); n = r.stdout.count('ROOM\t'); print('방 목록', n); bad += n < 75
    sys.exit(1 if bad else 0)
# 두 번 누르기가 듣지 않는 카카오톡: 되는 방법을 찾아 열고, 다음에는 그 방법부터 씀
STATE = os.path.join(os.path.expanduser('~'), 'KakaoPhotoSorter', 'state.json')
def reset():
    if os.path.exists(STATE): os.remove(STATE)
for args, title, want, text, extra, env in (
    (['2', 'way=invoke'], '항목 실행으로만 열림', 0, '방 열기 성공: 항목 실행', [], {}), (['55', 'way=menu'], '메뉴로만 열림', 0, '방 열기 성공: 오른쪽 단추 메뉴', [], {}),
    (['2', 'way=real'], '실제 마우스로만 열림', 0, '방 열기 성공: 실제 마우스', [], {}), (['2', 'title'], '창 이름이 다름', 0, '창 안의 제목으로 확인', [], {}),
    (['2', 'way=none'], '어떻게 해도 안 열림', 1, '점검: 창', [], {}), (['2', 'way=none', 'self=45'], '사용자가 직접 엶', 0, 'HELP\t시험방 하나', ['-Ask'], {}),
    (['2', 'way=none'], '사용자도 열지 않음', 1, '직접 열어', ['-Ask'], dict(KPS_ASK_SEC='5'))):
    reset(); p = subprocess.Popen([fake, *args]); time.sleep(6); t = time.time()
    try:
        r = run('-OpenOnly', '-Rooms', '시험방 하나', '-Keep', tempfile.mkdtemp(), *extra, **env); out = r.stdout + r.stderr; again = ''
        if 'way=menu' in args: p.kill(); p.wait(); p = subprocess.Popen([fake, *args]); time.sleep(6); again = run('-OpenOnly', '-Rooms', '시험방 하나', '-Keep', tempfile.mkdtemp()).stdout
    finally: p.kill(); p.wait()
    ok = r.returncode == want and text in out and 'FORBIDDEN' not in LOG() and (not again or ('방 열기 성공: 오른쪽' in again and '안 됨' not in again))
    bad += not ok; print('통과' if ok else '실패', title, '%.0f초' % (time.time() - t)); print('   ', (out + again).strip().replace('\n', '\n    '))
    if not ok: print('    가짜 창:', LOG()[:900])
reset(); sys.exit(1 if bad else 0)
