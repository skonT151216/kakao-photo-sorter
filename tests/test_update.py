"""켜져 있는 옛 프로그램을 새 설치 파일이 바꾸고 다시 여는지"""
import os, sys, json, time, threading, subprocess, hashlib, shutil, http.server
sys.stdout.reconfigure(encoding='utf-8')
exe = os.path.abspath(sys.argv[1]); data = open(exe, 'rb').read(); S = {}
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        b = json.dumps(S['rels']).encode() if 'releases' in self.path else S['data']; self.send_response(200); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=s.serve_forever, daemon=True).start(); U = 'http://127.0.0.1:%d' % s.server_port
os.environ['KPS_UPDATE_API'] = U + '/releases'; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src')); import app, update
def rel(v, **k): return dict(tag_name='v' + v, body='- %s 바뀐 점' % v, assets=[dict(name='KakaoPhotoSorter_Setup.exe', browser_download_url=U + '/f.exe', size=len(data), digest='sha256:' + hashlib.sha256(data).hexdigest())], **k)
S.update(data=data, rels=[rel('9.1.0'), rel('9.0.0'), rel('0.1.0'), rel('9.2.0', draft=True)])
i = update.check(app.VERSION); print(i['version'], i['versions'], repr(i['notes'])); assert i['version'] == '9.1.0' and i['versions'] == 2 and '9.0.0' in i['notes']
assert update.check('9.1.0') is None
S['data'] = data[:-5] + b'xxxxx'
try: update.download(i); raise SystemExit('망가진 파일을 받아들임')
except IOError as x: print('망가진 파일 거절:', x)
S['data'] = data; got = []; path = update.download(i, lambda d, n: got.append(d)); assert open(path, 'rb').read() == data and got[-1] == len(data)
os.makedirs(app.INSTALL, exist_ok=True); open(app.EXE, 'wb').write(data + b'\0' * 16)      # 크기가 다른 '옛 프로그램'
old = subprocess.Popen([app.EXE]); time.sleep(8); assert old.poll() is None, '옛 프로그램이 켜지지 않음'
new = update.run_installer(path); time.sleep(8); assert os.path.getsize(app.EXE) == len(data) + 16, '켜져 있는데 바뀜'
subprocess.run(['taskkill', '/T', '/F', '/PID', str(old.pid)], capture_output=True); new.wait(60); time.sleep(6)
assert os.path.getsize(app.EXE) == len(data); q = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq KakaoPhotoSorter.exe'], capture_output=True, text=True, errors='replace').stdout; print(q); assert 'KakaoPhotoSorter.exe' in q
subprocess.run(['taskkill', '/F', '/IM', 'KakaoPhotoSorter.exe'], capture_output=True); time.sleep(2); shutil.rmtree(app.INSTALL); print('OK')
