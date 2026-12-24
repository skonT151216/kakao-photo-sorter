# -*- coding: utf-8 -*-
"""업데이트 - GitHub 릴리스에서 새 버전을 확인하고 설치 파일을 내려받아 실행 (SkonPDF 와 같은 방식)"""
import hashlib, json, os, re, ssl, subprocess, tempfile, urllib.request

REPO = 'skonT151216/kakao-photo-sorter'
API = os.environ.get('KPS_UPDATE_API') if not getattr(__import__('sys'), 'frozen', False) else None
API = API or 'https://api.github.com/repos/%s/releases' % REPO

def ver(s): return tuple(int(x) for x in re.findall(r'\d+', s or '')[:3]) or (0,)
def _open(url, timeout, **h):
    # 윈도우 인증서 저장소를 씀 (학교 보안 프로그램의 인증서도 포함)
    return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'KakaoPhotoSorter', **h}), timeout=timeout, context=ssl.create_default_context())

def check(current):
    """새 버전이 있으면 {version, notes, versions, url, size, sha256}, 없으면 None"""
    with _open(API + '?per_page=50', 8, Accept='application/vnd.github+json') as r: rels = json.load(r)
    rels = [x for x in rels if not x.get('draft') and not x.get('prerelease') and ver(x['tag_name']) > ver(current)]
    rels = sorted(rels, key=lambda x: ver(x['tag_name']), reverse=True)
    for i, x in enumerate(rels):
        a = next((a for a in x.get('assets', []) if a['name'].lower().endswith('.exe') and 'setup' in a['name'].lower()), None)
        if not a: continue
        rest = rels[i:]; body = lambda y: (y.get('body') or '').strip() or '- 개선 사항이 반영됐습니다.'
        notes = body(x) if len(rest) == 1 else '\n\n'.join('[%s]\n%s' % (y['tag_name'].lstrip('v'), body(y)) for y in rest)
        return dict(version=x['tag_name'].lstrip('v'), notes=notes, versions=len(rest), url=a['browser_download_url'], size=a.get('size', 0), sha256=(a.get('digest') or '').replace('sha256:', ''))
    return None

def download(info, progress=lambda done, total: None, cancelled=lambda: False):
    dest = os.path.join(tempfile.gettempdir(), 'KakaoPhotoSorter_Setup_%s.exe' % info['version']); h = hashlib.sha256(); done = 0
    with _open(info['url'], 30) as r, open(dest + '.part', 'wb') as f:
        total = int(r.headers.get('Content-Length') or info['size'] or 0)
        while True:
            if cancelled(): raise InterruptedError('취소했습니다.')
            b = r.read(256 * 1024)
            if not b: break
            f.write(b); h.update(b); done += len(b); progress(done, total)
    if (info['size'] and done != info['size']) or (info['sha256'] and h.hexdigest() != info['sha256']): raise IOError('내려받은 파일이 완전하지 않습니다. 다시 시도해 주세요.')
    os.replace(dest + '.part', dest); return dest

def run_installer(path):
    """조용히 설치. 새 설치 파일이 이 프로그램이 닫히기를 기다렸다가 바꾸고 다시 열어 줌"""
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT='1')
    fl = (subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP) if os.name == 'nt' else 0
    return subprocess.Popen([path, '--update'], close_fds=True, creationflags=fl, env=env)
