# -*- coding: utf-8 -*-
"""받은 사진을 활동별로 나눠 정리 폴더(구글드라이브 등)에 넣는 부분.
사진은 어디에도 전송하지 않고 폴더에 복사만 함. 원본·기존 파일은 지우거나 덮어쓰지 않음."""
import sys, os, re, json, glob, hashlib, shutil, unicodedata, datetime as dt, time
try: import msvcrt
except ImportError: msvcrt = None

HOME = os.path.join(os.path.expanduser('~'), 'KakaoPhotoSorter')      # 설정과 기록. AppData 는 쓰지 않음
SORT = os.path.join(HOME, 'sort.json'); STATE = os.path.join(HOME, 'state.json'); CONFIG = os.path.join(HOME, 'settings.json')
os.makedirs(HOME, exist_ok=True)
DEFAULT = dict(rooms=[], keep=os.path.join(os.path.expanduser('~'), '카톡사진보관'), target='', auto=True, days=[0, 1, 2, 3, 4], time='11:00', video=True)
ACT = ('수업|특강|체험|행사|대회|경기|캠프|축제|캠페인|연수|협의회|동아리|워크숍|교육|공연(?!장)|전시|견학|탐방|봉사|'
       '입학식|개학식|졸업식|방학식|수료식|임명장 수여|선거|토론회|간담회|콘서트|플로깅|발표회|체육대회|부스|환영회|실습|놀이|상담|멘토링')
CLASS_RX = re.compile(r'^\s*(\d)\s*(?:[-–]|학년)\s*(\d{1,2})\s*(?:반)?\s*(?:[\(\[]?\s*(\d)\s*교시\s*[\)\]]?)?\s*[:,]?\s*(.+)$')
SHORT_RX = re.compile(r'^[^\n?!]{2,30}(?:%s)$' % ACT)
CAND_RX = re.compile(r'([가-힣A-Za-z0-9·&\'\"()\[\] ]{0,24}(?:%s))' % ACT)

def log(m):
    line = '%s [분류] %s' % (dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S'), m)
    with open(os.path.join(HOME, 'log_%s.txt' % dt.date.today().strftime('%Y%m')), 'a', encoding='utf-8') as f: f.write(line + '\n')
    if sys.stdout: print(line)

VIDEO = ('.mp4', '.mov', '.avi', '.mkv', '.wmv', '.m4v', '.3gp', '.webm')
def is_video(f): return os.path.splitext(f)[1].lower() in VIDEO
def amount(files): return ('동영상 %d개' if files and is_video(files[0]) else '사진 %d장') % len(files)
def minute(key):
    """묶음이 올라온 시각(분). 동영상은 파일 이름에 시각이 없을 수 있음 → None"""
    h, m = int(key[9:11]), int(key[11:13]); return h * 60 + m if h < 24 and m < 60 else None

CONF = {}
def settings():
    CONF.clear(); CONF.update(DEFAULT)
    try: CONF.update(json.load(open(CONFIG, encoding='utf-8')))
    except FileNotFoundError: pass
    return CONF
def write(path, x):
    with open(path + '.tmp', 'w', encoding='utf-8') as f: json.dump(x, f, ensure_ascii=False, indent=1)
    for q in range(8):                     # 다른 창이 그 파일을 읽는 순간에는 바꾸지 못할 수 있어 몇 번 다시 해 봄
        try: os.replace(path + '.tmp', path); return
        except PermissionError:
            if q == 7: raise
            time.sleep(0.1 * (q + 1))
def save_settings(c): write(CONFIG, c); settings()
settings()
def safe(r):
    """방 이름을 폴더 이름으로. engine.ps1 의 RoomSafe 와 같아야 함"""
    return re.sub(r'[\\/:*?"<>|]', '_', re.sub(r'\s+', ' ', re.sub('[\u200b-\u200f\u2060\ufeff]', '', r)).strip())
def roomdir(r): return os.path.join(CONF['keep'], safe(r))
def base(k):
    """묶음 번호. 번호가 같은 묶음이 다른 방에도 있으면 기록에는 '번호@방' 으로 적음"""
    return k.split('@')[0]

def load():
    try: return json.load(open(SORT, encoding='utf-8'))
    except FileNotFoundError: return {}
def save(s): write(SORT, s)

class Lock:
    def __enter__(self):
        self.f = open(os.path.join(HOME, 'sort.lock'), 'a+')
        for _ in range(60):
            if not msvcrt: return self
            try: self.f.seek(0); msvcrt.locking(self.f.fileno(), msvcrt.LK_NBLCK, 1); return self
            except OSError: time.sleep(0.5)
        raise RuntimeError('다른 분류 작업이 끝나지 않음')
    def __exit__(self, *a):
        if msvcrt: self.f.seek(0); msvcrt.locking(self.f.fileno(), msvcrt.LK_UNLCK, 1)
        self.f.close()

def drive():
    """정리 폴더. 구글드라이브의 드라이브 문자가 바뀌었으면 다른 문자에서 찾음. 없으면 새로 만들지 않고 알림"""
    t = CONF['target']
    if not t: raise RuntimeError('설정에서 정리 폴더를 골라 주세요')
    if os.path.isdir(t): return t
    if re.match(r'^[A-Za-z]:[\\/]', t) and re.search(r'[\\/](내 드라이브|My Drive|공유 드라이브|Shared drives)[\\/]', t):
        for d in 'DEFGHIJKLMNOPQRSTUVWXYZ':
            if os.path.isdir(d + t[1:]): return d + t[1:]
    raise RuntimeError('정리 폴더를 찾지 못했습니다. 구글드라이브가 켜져 있고 로그인되어 있는지 확인해 주세요: ' + t)

def missing():
    """대화의 '사진 N장'과 받은 사진을 대조. 방마다 확인을 시작한 날부터 봄"""
    out = []; begin = state().get('begin', {}); rds = {room: roomdir(room) for room in CONF['rooms']}
    rds = {room: rd for room, rd in rds.items() if glob.glob(os.path.join(rd, '대화', '대화_*.txt'))}
    RS = {room: analyse_room(rd) for room, rd in rds.items()}
    # 받은 기록은 있는데 다른 방 것으로 적혔거나(설치 전 기록) 보관 폴더에 없는 묶음. 시각과 수가 맞으면 받은 것으로 침
    done = state().get('done', {}); keys = [k for R in RS.values() for k in R]
    many = {k for k in keys if keys.count(k) > 1} | {base(k) for k in done if '@' in k}      # 두 방에 같은 번호가 있는 묶음은 방까지 따짐
    name = lambda room, k: '%s@%s' % (k, safe(room)) if k in many else k
    paired = {name(room, k) for room, R in RS.items() for k, r in R.items() if r['i'] is not None}; got = {}
    for k, v in done.items():
        i = name(v.get('room') or '', base(k))
        if i not in paired and v.get('files'): got.setdefault(k[:8], {})[i] = (max(len(v['files']), v.get('n') or 0), is_video(v['files'][0]))
    for room, R in RS.items():
        for k, r in R.items():
            i = name(room, k)
            if i not in paired: got.setdefault(k[:8], {})[i] = (len(r['files']), is_video(r['files'][0]))
    for room, rd in rds.items():
        R = RS[room]; used = {r['i'] for r in R.values()}
        # 한 장도 받지 못한 방도 알 수 있게, 확인을 시작한 날(엔진 기록)과 대화를 처음 내보낸 날도 봄
        days = [k[:8] for k in R] + [m[1] for m in (re.match(r'대화_(\d{8})', os.path.basename(f)) for f in glob.glob(os.path.join(rd, '대화', '대화_*.txt'))) if m] + ([begin[room].replace('-', '')] if begin.get(room) else [])
        if not days: continue
        first = min(days)
        for i, x in enumerate(chat(rd)):
            if not (x['n'] and x['d'] >= first and i not in used and (CONF['video'] or not x['v'])): continue
            day = got.get(x['d'], {})
            hit = next((k for k, (n, v) in sorted(day.items()) if v == x['v'] and ((minute(k) is None and v) or (n == x['n'] and minute(k) is not None and abs(minute(k) - x['t']) <= 1))), None)
            if hit: del day[hit]; continue
            out.append((x['d'], '[%s] %s.%s %02d:%02d %s %s' % (room, x['d'][4:6], x['d'][6:], x['t'] // 60, x['t'] % 60, person(x['who']), ('동영상 %d개' if x['v'] else '사진 %d장') % x['n']), room))
    return out

def back(rooms, days=7):
    """방마다 빠진 것이 있는 가장 이른 날(최근 며칠 안). 다음 저장 때 그날부터 다시 확인"""
    lim = (dt.date.today() - dt.timedelta(days=days)).strftime('%Y%m%d')
    try: miss = [m for m in missing() if m[0] >= lim]
    except Exception as x: log('빠진 것 확인 실패: %s' % x); miss = []
    return [(lambda d: '%s-%s-%s' % (d[:4], d[4:6], d[6:]) if d else '')(min((m[0] for m in miss if m[2] == r), default='')) for r in rooms]

def person(n):
    n = re.sub(r'\(.*?\)', '', n); n = re.sub(r'선생님.*$', '', n); return re.sub(r'[^가-힣A-Za-z0-9]', '', n) or '이름없음'
def nfc(s): return unicodedata.normalize('NFC', s)      # 자모가 나뉜 한글(맥에서 온 글 등)을 보통 한글로
def clean(n):
    n = re.sub('[\u200b\u200e\u200f\u2060\ufeff]', '', nfc(n)); n = re.sub(r'\s+', ' ', re.sub(r'[\\/:*?"<>|\x00-\x1f]', ' ', n))
    return n.strip(' .,~^/-')[:60].rstrip(' .,~^/-')

def chat(rd):
    fs = sorted(glob.glob(os.path.join(rd, '대화', '대화_*.txt')))
    if not fs: raise RuntimeError('대화 파일이 없음')
    with open(fs[-1], encoding='utf-8-sig', newline='') as f: t = nfc(f.read())
    t = t.replace('\r\n', '\n').replace('\r', '\n')
    d, M = None, []
    for l in t.split('\n'):
        m = re.match(r'-{5,} (\d+)년 (\d+)월 (\d+)일', l)
        if m: d = '%04d%02d%02d' % tuple(map(int, m.groups())); continue
        m = re.match(r'\[(.+?)\] \[(오전|오후) (\d+):(\d+)\] (.*)', l)
        if m: M.append(dict(d=d, t=(int(m[3]) % 12 + (12 if m[2] == '오후' else 0)) * 60 + int(m[4]), who=m[1], x=m[5]))
        elif M and d and not re.search(r'님이 (나갔|.*초대)', l): M[-1]['x'] += '\n' + l
    for x in M:
        x['x'] = x['x'].strip(); m = re.fullmatch(r'(사진|동영상)(?: (\d+)[장개])?', x['x']); x['n'] = int(m[2] or 1) if m else 0; x['v'] = bool(m) and m[1] == '동영상'
    return M

def bundles(rd):
    B = {}
    for f in sorted(glob.glob(os.path.join(rd, '사진', '*', 'KakaoTalk_*'))):
        m = re.match(r'KakaoTalk_(\d{8}_\d{9})_\d+\.\w+$', os.path.basename(f))
        if m: B.setdefault(m[1], []).append(f)
    return B

DONE = ('올림', '올리지 않음')
def sums(r):
    try: return sorted(md5(f) for f in r['files'])
    except OSError: return None
def analyse():
    R, S = {}, load(); RS = [(room, analyse_room(roomdir(room))) for room in CONF['rooms'] if glob.glob(os.path.join(roomdir(room), '대화', '대화_*.txt'))]
    seen = [k for _, Q in RS for k in Q]; many = {k for k in seen if seen.count(k) > 1}
    for room, Q in RS:
        for k, r in Q.items():
            # 기록에 쓰는 이름은 묶음 번호. 다른 방이 그 번호를 쓰고 있으면 '번호@방'
            r['room'] = room; own = '%s@%s' % (k, safe(room)); old = S.get(k)
            if own not in S and k in many and any(sums(q) == sums(r) for q in R.values() if base(q['key']) == k and sums(q)): continue      # 두 방에 올라온 똑같은 묶음
            mine = not old or old.get('room') == safe(room) or (old.get('room') is None and (k not in many or not old.get('md5'))) or bool(old.get('md5')) and old['md5'] == sums(r)
            r['key'] = own if own in S or not mine or k in R else k; R[r['key']] = r
    # 후보 이름은 아직 정리하지 않은 것만 찾음 (기록이 쌓여도 느려지지 않게)
    todo = [r for k, r in R.items() if S.get(k, {}).get('status') not in DONE and not r['auto']]
    if todo:
        ALL = {room: chat(roomdir(room)) for room in {r['room'] for r in R.values()}}; N = named(ALL, S)
        for r in todo:
            d0 = dt.datetime.strptime(r['key'][:8], '%Y%m%d'); near = {(d0 + dt.timedelta(days=i)).strftime('%Y%m%d') for i in range(-3, 4)}
            r['cands'] = cands(r, {a: [x for x in M if x['d'] == r['key'][:8]] for a, M in ALL.items()}, [x for x in N if x[0] in near])
    return dict(sorted(R.items()))

def analyse_room(rd):
    M, B, R, used = chat(rd), bundles(rd), {}, {}
    # 시각을 아는 묶음부터 대화의 '사진 N장'·'동영상'과 짝지음. 시각을 모르는 동영상은 그날 남은 것이 하나뿐일 때만
    for k, fs in sorted(B.items(), key=lambda z: (minute(z[0]) is None, z[0])):
        t = minute(k); v = is_video(fs[0])
        c = [i for i, x in enumerate(M) if x['n'] == len(fs) and x['v'] == v and x['d'] == k[:8] and (t is None or abs(x['t'] - t) <= 1) and i not in used]
        if t is not None and len(c) > 1: c = [i for i in c if M[i]['t'] == t] or c      # 앞뒤 1분에 수가 같은 글이 여럿이면 시각이 똑같은 것
        if t is None and sum(1 for q in B if q[:8] == k[:8] and minute(q) is None and is_video(B[q][0])) > 1: c = []
        R[k] = dict(key=k, files=fs, i=c[0] if len(c) == 1 else None, cap='', who=M[c[0]]['who'] if len(c) == 1 else '', t=t if t is not None else (M[c[0]]['t'] if len(c) == 1 else None))
        if len(c) == 1: used[c[0]] = k
    claimed = set()
    for r in R.values():                                  # 1) 사진 바로 뒤(10분 안)의 같은 사람 글. 연달아 올린 묶음은 설명을 함께 씀
        if r['i'] is None: continue
        p = M[r['i']]
        for j in range(r['i'] + 1, len(M)):
            x = M[j]
            if x['d'] != p['d'] or x['t'] - p['t'] > 15: break
            if x['who'] == p['who'] and not x['n']: r['cap'], r['j'] = x['x'], j; claimed.add(j); break
    for i, p in enumerate(M):                             # 받지 못한 사진·동영상에 붙은 설명을 다른 사진의 설명으로 쓰지 않음
        if not p['n'] or i in used: continue
        for j in range(i + 1, len(M)):
            x = M[j]
            if x['d'] != p['d'] or x['t'] - p['t'] > 15: break
            if x['who'] == p['who'] and not x['n']: claimed.add(j); break
    for r in R.values():                                  # 2) 바로 앞(5분 안)의 글 가운데 다른 사진이 쓰지 않은 것
        if r['i'] is None or r['cap']: continue
        p = M[r['i']]
        for j in range(r['i'] - 1, -1, -1):
            x = M[j]
            if x['d'] != p['d'] or p['t'] - x['t'] > 5: break
            if x['who'] == p['who'] and not x['n'] and j not in claimed: r['cap'], r['j'] = x['x'], j; claimed.add(j); break
    for r in R.values():                                  # 3) 그날 늦게 올라온 "1-2(3교시) ..." 형식의 글 (그 사람의 설명 없는 묶음이 하나일 때만)
        if r['i'] is None or r['cap']: continue
        p = M[r['i']]
        if sum(1 for q in R.values() if q['i'] is not None and not q['cap'] and q['who'] == r['who'] and q['key'][:8] == p['d']) != 1: continue
        late = [j for j in range(r['i'] + 1, len(M)) if M[j]['d'] == p['d'] and M[j]['who'] == p['who'] and j not in claimed and not M[j]['n'] and parse(M[j]['x'])]
        if len(late) == 1: r['cap'] = M[late[0]]['x']; claimed.add(late[0])
    for r in R.values():
        r['auto'] = parse(r['cap']); r['cands'] = []
    return R

def tail(s): return re.sub(r'\s*(?:활동)?\s*(?:사진|동영상|영상)?\s*(?:입니다|이에요|예요|이예요|했습니다|했어요)?\s*[.!~^ㅎㅋ♡♥❤️🤍🩵]*$', '', s.strip()).strip()

def parse(cap):
    """설명이 분명하면 (활동명, 파일머리) 를 돌려줌"""
    cap = tail(cap)
    if '\n' in cap or not cap or re.search(r'내일|안내|신청|시간표|일정|부탁|자료|명단|정답|분실|주세요|바랍니다', cap): return None
    m = CLASS_RX.match(cap)
    if m and re.search(ACT, m[4]) and len(m[4]) <= 40:
        return clean(m[4]), '%s-%s_%s' % (m[1], m[2], (m[3] + '교시_') if m[3] else '')
    if SHORT_RX.match(cap) and re.search(r'\s', cap): return clean(cap), ''
    return None

NOT_ACT = re.compile(r'보관|분실|주인|찾아가|찾습니다|감사합니다|고맙습니다')

def named(ALL, S):
    """활동 이름을 알 수 있는 글과, 사용자가 직접 정한 이름 모음 (날짜, 시각, 사람, 이름, 묶음)"""
    out = []
    for M in ALL.values():
        for x in M:
            p = None if x['n'] else parse(x['x'])
            if p: out.append((x['d'], x['t'], person(x['who']), p[0], ''))
    for k, v in S.items():
        if v.get('how') == '직접 정함' and v.get('folder') and v.get('files'):
            out.append((k[:8], minute(k) if minute(k) is not None else 720, v.get('who') or v['files'][0].split('_')[-2], v['folder'].split(' ', 1)[1], k))
    return out

def themes(names):
    """서로 다른 활동 이름 두 개 이상에 똑같이 들어 있는 말(두 낱말 이상). 예: 우리가 만드는 수업"""
    g = {}
    for n in set(names):
        w = n.split()
        for i in range(len(w)):
            for j in range(i + 2, len(w) + 1): g.setdefault(' '.join(w[i:j]), set()).add(n)
    c = sorted((x for x, v in g.items() if len(v) > 1 and len(x) >= 5 and re.search(ACT, x)), key=len, reverse=True)
    return [x for i, x in enumerate(c) if not any(x in y for y in c[:i])]

MINE = '앞에서 정한 이름'
def cands(r, ALL, N):
    """후보 [이름, 근거]. 가능성이 높은 순서"""
    out = []; day = r['key'][:8]; t = r['t'] if r.get('t') is not None else 720; d0 = dt.datetime.strptime(day, '%Y%m%d')
    def add(s, why):
        s = clean(re.sub(r'^((오늘|내일|어제|\d+교시|지금|이번|아침|그리고|다음)\s+)+', '', s.strip()))
        if 4 <= len(s) <= 40 and s not in [o[0] for o in out]: out.append([s, why])
    for m in CAND_RX.finditer(r['cap']): add(m[1], '올린 분의 설명')
    say = lambda x: '%02d:%02d %s 선생님' % (x[1] // 60, x[1] % 60, x[2])
    same = sorted((x for x in N if x[0] == day and x[4] != r['key']), key=lambda x: abs(x[1] - t))
    around = [x[3] for x in N if x[4] != r['key'] and abs((dt.datetime.strptime(x[0], '%Y%m%d') - d0).days) <= 3]
    for th in themes(around):
        hit = next((x for x in same if th in x[3]), None)
        if hit: add(th, '%s 글, 며칠 사이 공통 주제' % say(hit))
    for x in same:                                        # 같은 날 직접 정한 이름은 맨 앞에
        if x[4] and x[3] not in [o[0] for o in out]: out.append([x[3], MINE])
    for x in same: add(x[3], '%s 글 (%d분 차이)' % (say(x), abs(x[1] - t)) if r.get('t') is not None else '%s 글 (같은 날)' % say(x))
    for M in ALL.values():
        for x in M:
            if x['d'] == day and not x['n'] and not parse(x['x']):
                for m in CAND_RX.finditer(x['x']): add(m[1], '%02d:%02d %s 선생님 안내 글' % (x['t'] // 60, x['t'] % 60, person(x['who'])))
    return out[:6]

def guess(r):
    """미리 채워 둘 이름. 근거가 한 주제로 모일 때만 채우고, 여러 활동이 섞인 날이나
    분실물·감사 인사가 붙은 사진은 비워 두고 후보만 보여 줌"""
    c = r['cands']
    if not c or NOT_ACT.search(r['cap']): return ''
    for s, why in c:                       # 앞에서 정한 이름이 이 설명에도 나오면 그 이름
        if why == MINE and words(s) and words(s) <= words(r['cap']) | set(re.findall(r'[가-힣A-Za-z]{2,}', r['cap'])): return s
    if c[0][1] == '올린 분의 설명' or c[0][1].endswith('공통 주제'): return c[0][0]
    return c[0][0] if len(c) == 1 and '차이' in c[0][1] else ''

def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()

def folder(key, name): return '%d.%d %s' % (int(key[4:6]), int(key[6:8]), name)
def place(root, n):
    """정리할 폴더. 한글 모양(NFC·NFD)만 다른 같은 이름의 폴더가 이미 있으면 그것을 씀"""
    d = os.path.join(root, n)
    if not os.path.isdir(d): d = next((os.path.join(root, x) for x in sorted(os.listdir(root)) if nfc(x) == n and os.path.isdir(os.path.join(root, x))), d)
    return d

def upload(r, name, head):
    root = drive(); d = place(root, folder(r['key'], name)); os.makedirs(d, exist_ok=True)
    pre = head + name; have = {}          # 예: 1-6_2교시_우리 동네 이야기 수업_01.jpg (올린 사람 이름은 넣지 않음)
    for f in os.listdir(d):
        p = os.path.join(d, f)
        if os.path.isfile(p): have.setdefault(os.path.getsize(p), []).append(p)
    out, n = [], 1
    for f in r['files']:
        h = md5(f); same = [p for p in have.get(os.path.getsize(f), []) if md5(p) == h]
        if same: out.append(same[0]); continue
        ext = os.path.splitext(f)[1].lower()
        while glob.glob(glob.escape(os.path.join(d, '%s_%02d' % (pre, n))) + '.*'): n += 1
        dst = os.path.join(d, '%s_%02d%s' % (pre, n, ext))
        try:
            shutil.copyfile(f, dst)
            if md5(dst) != h: raise RuntimeError('복사 확인 실패: ' + dst)
        except Exception:
            try: os.remove(dst)            # 방금 만들다 만 파일만 지움 (n 은 비어 있던 번호)
            except OSError: pass
            raise
        out.append(dst); n += 1; have.setdefault(os.path.getsize(dst), []).append(dst)      # 같은 묶음 안의 똑같은 사진도 한 장만
    return list(dict.fromkeys(out))

def already(S, r):
    """다른 방에 올라온 똑같은 묶음을 이미 드라이브에 넣었는지"""
    h = sorted(md5(f) for f in r['files'])
    return next((k for k, v in S.items() if k != r['key'] and v.get('status') == '올림' and v.get('md5') == h), None)

def finish(S, r, name, head, how):
    out = upload(r, name, head)
    S[r['key']] = dict(status='올림', folder=folder(r['key'], name), files=[os.path.basename(p) for p in out], md5=sorted(md5(f) for f in r['files']), who=person(r['who']), room=safe(r['room']), how=how, when=dt.datetime.now().isoformat('T', 'seconds')); save(S)
    log('정리함: %s <- %s %s (%s)' % (folder(r['key'], name), person(r['who']), amount(out), how))

PROBLEMS = []; LAST = {}
def run(plan=False):
    """설명이 분명한 묶음을 정리. 돌려주는 값: 며칠 사이 빠진 것의 안내 글 (방마다 하나)"""
    PROBLEMS.clear(); LAST.update(up=0, hold=0)
    with Lock():
        S, R = load(), analyse(); today = dt.date.today().strftime('%Y%m%d'); hold = 0
        if not plan: drive()
        for k, r in R.items():
            if S.get(k, {}).get('status') in DONE: continue
            try: dup = already(S, r)
            except OSError as x: PROBLEMS.append('%s 묶음을 읽지 못함: %s' % (k, x)); log('오류: ' + PROBLEMS[-1]); continue
            if dup:
                if plan: print('중복  ', k, '=', dup)
                else: S[k] = dict(status='올리지 않음', how='다른 방과 같은 사진 ' + dup, room=safe(r['room']), md5=sums(r), when=dt.datetime.now().isoformat('T', 'seconds')); save(S); log('다른 방과 같은 사진이라 건너뜀: ' + k)
                continue
            if r['auto']:
                if plan: print('올림  ', '[%s]' % r['room'], folder(k, r['auto'][0]), '|', r['auto'][1] + person(r['who']), amount(r['files']))
                else:
                    # 한 묶음에서 막혀도 나머지는 계속 정리
                    try: finish(S, r, r['auto'][0], r['auto'][1], '자동'); LAST['up'] += 1
                    except Exception as x: PROBLEMS.append('%s 을(를) 정리하지 못함: %s' % (folder(k, r['auto'][0]), x)); log('오류: ' + PROBLEMS[-1])
            else:
                hold += 1
                if plan: print('확인  ', k, '[%s]' % r['room'], person(r['who']), amount(r['files']), '| 설명:', r['cap'].replace('\n', ' ')[:40] or '없음', '| 추정:', guess(r) or '(비워 둠)', '| 후보:', r['cands'])
        LAST['hold'] = hold; miss = missing()
        for m in miss: log('빠진 것: ' + m[1])
        if not plan: log('이름이 필요한 사진·동영상 %d묶음' % hold)
        recent = [m for m in miss if m[0] >= (dt.date.today() - dt.timedelta(days=3)).strftime('%Y%m%d')]   # 오래된 것(기한 만료 등)은 기록만
        by = {}
        for m in recent: by.setdefault(m[2], []).append(m[1])
        return [x[0] + (' 외 %d건' % (len(x) - 1) if len(x) > 1 else '') for x in by.values()]

def waiting(all=False):
    """설명 없는 묶음은 하루 기다린 뒤 묻기. 설명은 있는데 애매한 묶음은 바로 묻기. all 이면 기다리지 않고 모두"""
    S, R = load(), analyse(); today = dt.date.today().strftime('%Y%m%d')
    return [r for k, r in R.items() if S.get(k, {}).get('status') not in DONE and not r['auto'] and (all or r['cap'] or k[:8] < today)]

def headof(r):
    m = CLASS_RX.match(r['cap'].split('\n')[0]) if r['cap'] else None
    return '%s-%s_%s' % (m[1], m[2], (m[3] + '교시_') if m[3] else '') if m else ''
def decide(key, name): return decide_many([key], name)
def decide_many(keys, name, on=lambda n: None):
    """여러 묶음을 한 이름으로 정리. 한 묶음에서 막혀도 나머지는 정리하고, 막힌 것이 있으면 끝에 알림.
    고르는 사이 다른 창이나 예약 실행이 먼저 처리한 묶음은 건드리지 않고 그 목록을 돌려줌"""
    with Lock():
        S, R = load(), analyse(); name = clean(name); bad = []; late = []
        if not name: raise RuntimeError('이름이 비어 있음')
        for i, key in enumerate(sorted(keys)):
            on(i)
            if S.get(key, {}).get('status') in DONE: late.append(key); log('이미 처리된 묶음이라 건너뜀: ' + key); continue
            if key not in R: bad.append('보관 폴더에서 사진을 찾지 못함: ' + key); log('오류: ' + bad[-1]); continue
            try: finish(S, R[key], name, headof(R[key]), '직접 정함')
            except Exception as x: log('오류: %s 정리하지 못함: %s' % (key, x)); bad.append(str(x))
        if bad: raise RuntimeError('%d묶음을 정리하지 못했습니다.\n%s' % (len(bad), bad[0]))
        return late
def skip(key): return skip_many([key])
def skip_many(keys):
    with Lock():
        S, R = load(), analyse(); late = []
        for key in keys:
            if S.get(key, {}).get('status') in DONE: late.append(key); log('이미 처리된 묶음이라 건너뜀: ' + key); continue
            S[key] = dict(status='올리지 않음', when=dt.datetime.now().isoformat('T', 'seconds')); log('올리지 않음: ' + key)
            if key in R: S[key].update(room=safe(R[key]['room']), md5=sums(R[key]))
        save(S); return late

PLAIN = set('사진 동영상 영상 활동 수업 오늘 우리 학생 학생들 아이들 선생님 선생님들 모습 진행 시간 입니다 합니다 했습니다 너무 정말 함께 열심히 모두 감사합니다'.split())
def words(cap):
    """설명에서 활동을 알아볼 만한 낱말. 반·교시와 흔한 말은 뺌"""
    out = set()
    for x in re.findall(r'[가-힣A-Za-z]{2,}', re.sub(r'\d+\s*(?:학년|반|교시|명|장|개)', ' ', tail(cap))):
        x = re.sub(r'(?:입니다|했습니다|합니다|에서|으로|이에요|예요|까지|부터|을|를|은|는|의|에)$', '', x)
        if len(x) >= 2 and x not in PLAIN: out.add(x)
    return out
def alike(a, b):
    """같은 활동으로 보이는지. 미리 골라 두는 데만 쓰고, 정리는 사용자가 확인한 뒤에 함"""
    if a['key'][:8] != b['key'][:8]: return False
    ga, gb = guess(a), guess(b); near = abs(a['t'] - b['t']) if None not in (a.get('t'), b.get('t')) else 999
    if NOT_ACT.search(a['cap']) or NOT_ACT.search(b['cap']): return False
    if a['cap'] and b['cap']:
        wa, wb = words(a['cap']), words(b['cap'])
        if wa and wb: return len(wa & wb) / min(len(wa), len(wb)) >= 0.5 or bool(ga and ga == gb and near <= 60)
        return near <= 20
    if a['who'] and a['who'] == b['who'] and near <= 30: return True
    if ga and ga == gb: return near <= 120
    return not a['cap'] and not b['cap'] and near <= 15
def similar(rs):
    """한 화면에 있는 묶음을 비슷한 것끼리 나눔. 많은 것부터.
    설명으로 활동을 알 수 있는 것끼리 먼저 나누고, 설명 없는 것은 한 활동에만 가까울 때 붙임 (두 활동 사이에 있으면 따로 둠)"""
    out, bare = [], []
    for r in rs:
        if not words(r['cap']): bare.append(r); continue
        g = next((g for g in out if all(alike(q, r) for q in g)), None)
        if g is not None: g.append(r)
        else: out.append([r])
    acts = list(out); near = lambda x: [g for g in acts if any(alike(q, r) for q in g for r in x)]; hit = {id(r): near([r]) for r in bare}
    for r in bare:
        if len(hit[id(r)]) == 1: hit[id(r)][0].append(r)
    for left in ([r for r in bare if not hit[id(r)]], [r for r in bare if len(hit[id(r)]) > 1]):
        while left:                                        # 설명 없는 것끼리 이어진 묶음
            c = [left.pop(0)]
            for q in c:
                c += [r for r in left if alike(q, r)]; left = [r for r in left if not any(r is x for x in c)]
            g = near(c) if not hit[id(c[0])] else []
            if len(g) == 1: g[0] += c
            else: out.append(c)
    return sorted((sorted(g, key=lambda r: r['key']) for g in out), key=lambda g: (-len(g), g[0]['key']))
def names_for(rs):
    """고른 묶음들에 어울리는 이름 후보. 여러 묶음에 두루 나온 것과 앞에서 직접 정한 이름을 먼저"""
    n = {}
    for r in rs:
        for i, (s, why) in enumerate(r['cands']):
            x = n.setdefault(s, [0, why]); x[0] += 10 - i + (20 if why == MINE else 0)
            if why == MINE: x[1] = why
    return [(s, x[1]) for s, x in sorted(n.items(), key=lambda z: -z[1][0])]
def name_guess(rs):
    g = [x for x in map(guess, rs) if x]
    return max(sorted(set(g)), key=g.count) if g else ''


def import_old():
    """설치 전에 쓰던 KakaoPhoto 폴더의 기록을 이어받음 (이미 올린 사진을 다시 올리지 않도록)"""
    old = os.path.join(os.path.expanduser('~'), 'KakaoPhoto')
    if os.path.exists(STATE) or not os.path.exists(os.path.join(old, 'state.json')): return False
    j = json.load(open(os.path.join(old, 'state.json'), encoding='utf-8-sig'))
    for v in j.get('done', {}).values(): v['kept'] = False; v['room'] = os.path.basename((v.get('dir') or '').replace('\\', '/')) ; v.pop('nas', None); v.pop('dir', None)
    first = next(iter([r for r in j.get('rooms', {}) if r != '_분류']), '')
    for v in j['done'].values(): v['room'] = v['room'] or first
    json.dump(j, open(STATE, 'w', encoding='utf-8'), ensure_ascii=False)
    if os.path.exists(os.path.join(old, 'sort.json')) and not os.path.exists(SORT): shutil.copyfile(os.path.join(old, 'sort.json'), SORT)
    if not CONF['rooms']:
        c = dict(CONF); c['rooms'] = [r for r in j.get('rooms', {}) if r != '_분류']; save_settings(c)
    log('이전 기록을 이어받음: 묶음 %d개' % len(j['done'])); return True

def state():
    try: return json.load(open(STATE, encoding='utf-8-sig'))
    except FileNotFoundError: return {}
def slot(now=None):
    """오늘 예약 시각. 실행하지 않는 요일이면 None"""
    now = now or dt.datetime.now()
    if now.weekday() not in CONF['days']: return None
    h, m = map(int, CONF['time'].split(':')); return now.replace(hour=h, minute=m, second=0, microsecond=0)
def due(now=None):
    """예약 실행이 지금 필요한 방 목록과, 정리만 남았는지"""
    now = now or dt.datetime.now(); s = slot(now)
    if not CONF['auto'] or not s or now < s: return [], False
    r = state().get('rooms', {}); ok = lambda n: bool(r.get(n)) and dt.datetime.fromisoformat(r[n]) >= s
    return [n for n in CONF['rooms'] if not ok(n)], not ok('_분류')
def mark_sorted():
    j = state(); j.setdefault('rooms', {})['_분류'] = dt.datetime.now().isoformat('T', 'seconds'); j.setdefault('done', {})
    write(STATE, j)
