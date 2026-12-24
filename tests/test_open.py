import os, sys, subprocess, time, tempfile
sys.stdout.reconfigure(encoding='utf-8')
eng = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'engine.ps1'); fake = os.path.abspath(sys.argv[1]); bad = 0
def run(*a): return subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', eng, *a], capture_output=True, encoding='utf-8', errors='replace')
for args, title, room, want in ((['2'], '위쪽 방', '시험방 하나', 0), (['2'], '앞부분이 같은 다른 방', '시험방 하나 뒤풀이', 0), (['55'], '아래쪽 방', '시험방 하나', 0), (['79'], '맨 끝 방', '시험방 하나', 0), (['55', 'min'], '최소화된 창', '시험방 하나', 0), (['55', 'filter'], '다른 분류로 된 목록', '시험방 하나', 0), (['55'], '없는 방', '없는 방 이름', 1)):
    p = subprocess.Popen([fake, *args]); time.sleep(6); t = time.time()
    try: r = run('-OpenOnly', '-Rooms', room, '-Keep', tempfile.mkdtemp())
    finally: p.kill(); p.wait()
    ok = r.returncode == want; bad += not ok; print('통과' if ok else '실패', title, '%.0f초' % (time.time() - t)); print('   ', (r.stdout + r.stderr).strip().replace('\n', '\n    '))
    if not ok: print('    가짜 창:', open(os.path.join(os.environ['TEMP'], 'fake.log'), encoding='utf-8').read()[:900])
p = subprocess.Popen([fake, '55']); time.sleep(6); r = run('-ListRooms'); p.kill(); n = r.stdout.count('ROOM\t'); print('방 목록', n); bad += n < 75
sys.exit(1 if bad else 0)
