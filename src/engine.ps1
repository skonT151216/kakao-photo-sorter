# 카카오톡 PC판에서 대화와 사진을 저장만 하는 부분 (메시지 전송·공유·삭제 기능 없음)
#   -Rooms "방1|방2"  -Keep 보관폴더  -Since 날짜   : 저장
#   -OpenOnly                                       : 방을 찾아 열 수 있는지만 확인
#   -ListRooms                                      : 채팅 목록의 방 이름 출력
#   -Back "날짜|날짜"                               : 방마다 이 날짜부터 다시 확인 (빠진 사진이 있을 때)
#   -Ask                                            : 방을 못 열면 사용자가 직접 열 때까지 잠시 기다림
#   -Ways "1,5"                                     : 방을 여는 방법을 정함 (시험용)
param([string]$Rooms, [string]$Keep, [string]$Since, [switch]$ListRooms, [switch]$OpenOnly, [switch]$NoVideo, [string]$Back, [switch]$Ask, [string]$Ways)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$HomeDir = Join-Path $env:USERPROFILE 'KakaoPhotoSorter'
$AskSec = if ($env:KPS_ASK_SEC) { [int]$env:KPS_ASK_SEC } else { 120 }   # 직접 열어 주기를 기다리는 시간(초)
$RecvDir = Join-Path ([Environment]::GetFolderPath('MyDocuments')) '카카오톡 받은 파일'
New-Item -ItemType Directory -Force $HomeDir | Out-Null
# 띄어쓰기 모양이 다르거나 보이지 않는 글자가 섞여도 같은 이름으로 봄
function Norm($s) { ("$s" -replace '[\u200B-\u200F\u2060\uFEFF]', '' -replace '\s+', ' ').Trim() }
function UseRoom($n) {
  $n = Norm $n
  $script:RoomName = $n; $script:RoomHwnd = 0
  $script:RoomItemRx = '^(?:[^,]{1,10}, )?' + [regex]::Escape($n) + '(,| |$)'
  $script:RoomExactRx = '^(?:[^,]{1,10}, )?' + [regex]::Escape($n) + '(,|$)'
  $script:RoomTitleRx = '^(?:[^,]{1,10}, )?' + [regex]::Escape($n) + '$'
  $script:RoomSafe = $n -replace '[\\/:*?"<>|]', '_'
  $script:RoomDir = Join-Path $Keep $script:RoomSafe
  $script:ChatDir = Join-Path $script:RoomDir '대화'
  New-Item -ItemType Directory -Force $script:ChatDir | Out-Null
}
$RoomList = @($Rooms.Split('|') | ForEach-Object { $_.Trim() } | Where-Object { $_ } | Select-Object -Unique)
$StateFile = Join-Path $HomeDir 'state.json'
$LogFile   = Join-Path $HomeDir ('log_{0:yyyyMM}.txt' -f (Get-Date))

# 보안 프로그램 등이 파일을 잠깐 붙잡고 있을 때 몇 번 다시 해 봄
function Retry([scriptblock]$b) { for ($q = 1; ; $q++) { try { return (& $b) } catch { if ($q -ge 8) { throw }; Start-Sleep -Milliseconds (150 * $q) } } }
function Log($m) { $l = '{0:yyyy-MM-dd HH:mm:ss} {1}' -f (Get-Date), $m; try { Retry { [IO.File]::AppendAllText($LogFile, $l + "`r`n", [Text.Encoding]::UTF8) } } catch { }; Write-Output $l }

# 값을 돌려주는 함수 안에서 쓰는 기록. 돌려주는 값에 섞이지 않게 화면에는 따로 내보냄
function Say($m) { $l = Log $m; [Console]::Out.WriteLine($l); [Console]::Out.Flush() }
# 상태: done = 묶음별 저장 기록
#       번호가 같은 묶음이 다른 방에도 있으면 둘째 방 것은 '번호@방' 으로 적음
$State = @{ rooms = @{}; done = @{}; fail = @{}; begin = @{}; way = 0 }   # rooms = 방별 마지막 성공 시각, '_분류' = 드라이브 넣기 성공 시각, begin = 방마다 확인을 시작한 첫날
if (Test-Path $StateFile) {
  $j = [IO.File]::ReadAllText($StateFile, [Text.Encoding]::UTF8) | ConvertFrom-Json
  if ($j.rooms) { foreach ($p in $j.rooms.PSObject.Properties) { $State.rooms[$p.Name] = [string]$p.Value } }
  if ($j.fail) { foreach ($p in $j.fail.PSObject.Properties) { $State.fail[$p.Name] = [int]$p.Value } }
  if ($j.begin) { foreach ($p in $j.begin.PSObject.Properties) { $State.begin[$p.Name] = [string]$p.Value } }
  if ($j.way) { $State.way = [int]$j.way }
  foreach ($p in $j.done.PSObject.Properties) { $State.done[$p.Name] = @{ n = [int]$p.Value.n; files = @($p.Value.files); kept = [bool]$p.Value.kept; room = [string]$p.Value.room; item = [string]$p.Value.item } }
}
function SaveState { $tmp = "$StateFile.tmp"; [IO.File]::WriteAllText($tmp, ($State | ConvertTo-Json -Depth 6), [Text.Encoding]::UTF8); Retry { Move-Item -LiteralPath $tmp -Destination $StateFile -Force } }

$Today = (Get-Date).Date
$mutex = New-Object Threading.Mutex($false, 'KakaoPhotoSorterEngine')
$free = $false; try { $free = $mutex.WaitOne(0) } catch [Threading.AbandonedMutexException] { $free = $true }
if (-not $free) { Log '이미 실행 중이라 끝냄'; exit 5 }

Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
Add-Type @"
using System; using System.Runtime.InteropServices;
public static class KU {
 [StructLayout(LayoutKind.Sequential)] public struct PT { public int X; public int Y; }
 [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
 [DllImport("user32.dll")] static extern bool SetProcessDpiAwarenessContext(IntPtr v);
 [DllImport("user32.dll")] static extern uint GetDpiForWindow(IntPtr h);
 [DllImport("user32.dll")] static extern IntPtr SetThreadDpiAwarenessContext(IntPtr v);
 // 배율이 다른 모니터에서도 좌표가 맞도록 이 실행 흐름에도 함께 적용
 public static void Aware(){ bool ok=false; try { ok=SetProcessDpiAwarenessContext((IntPtr)(-4)); } catch {} if(!ok) SetProcessDPIAware(); try { SetThreadDpiAwarenessContext((IntPtr)(-4)); } catch {} }
 [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr a, int x, int y, int w, int t, uint f);
 [DllImport("user32.dll")] static extern int GetWindowLong(IntPtr h, int i);
 [DllImport("user32.dll")] static extern bool GetCursorPos(out PT p);
 [DllImport("user32.dll")] static extern bool SetCursorPos(int x, int y);
 [DllImport("user32.dll")] static extern int GetSystemMetrics(int i);
 [DllImport("user32.dll")] static extern void mouse_event(uint f, uint x, uint y, uint d, UIntPtr e);
 [DllImport("user32.dll")] static extern IntPtr WindowFromPoint(PT p);
 [DllImport("user32.dll")] static extern IntPtr GetAncestor(IntPtr h, uint f);
 public static IntPtr RootAt(int x,int y){ PT p; p.X=x; p.Y=y; return GetAncestor(WindowFromPoint(p),2); }
 public static bool IsTop(IntPtr h){ return (GetWindowLong(h,-20)&8)!=0; }
 public static void Top(IntPtr h,bool on){ SetWindowPos(h,(IntPtr)(on?-1:-2),0,0,0,0,0x53); }
 // 실제 마우스로 두 번 누름. 그 자리에 보이는 창이 h 일 때만 누르고 마우스는 제자리로 돌려놓음
 public static bool RealDouble(IntPtr h,int x,int y){ PT o; if(!GetCursorPos(out o)) return false; if(RootAt(x,y)!=h) return false;
  try { if(!SetCursorPos(x,y)) return false; System.Threading.Thread.Sleep(120); if(RootAt(x,y)!=h) return false;
   uint d=2,u=4; if(GetSystemMetrics(23)!=0){ d=8; u=16; }
   for(int i=0;i<2;i++){ mouse_event(d,0,0,0,UIntPtr.Zero); System.Threading.Thread.Sleep(30); mouse_event(u,0,0,0,UIntPtr.Zero); System.Threading.Thread.Sleep(70); }
   return true; } finally { System.Threading.Thread.Sleep(80); SetCursorPos(o.X,o.Y); } }
 public static void Right(IntPtr h,int x,int y){ PT p; p.X=x; p.Y=y; ScreenToClient(h,ref p); IntPtr l=LP(p.X,p.Y); PostMessage(h,0x200,IntPtr.Zero,l); System.Threading.Thread.Sleep(80); PostMessage(h,0x204,(IntPtr)2,l); System.Threading.Thread.Sleep(40); PostMessage(h,0x205,IntPtr.Zero,l); }
 // 거리 값은 화면 배율 200% 에서 잰 것이라 창의 배율에 맞춰 바꿈
 public static double K(IntPtr h){ try { uint d=GetDpiForWindow(h); if(d>0) return d/192.0; } catch {} return 0.5; }
 [DllImport("user32.dll")] static extern bool ScreenToClient(IntPtr h, ref PT p);
 [DllImport("user32.dll")] static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
 static IntPtr LP(int x,int y){ return (IntPtr)((y<<16)|(x&0xffff)); }
 public static void Click(IntPtr h,int x,int y,int n){ PT p; p.X=x; p.Y=y; ScreenToClient(h,ref p); IntPtr l=LP(p.X,p.Y);
  PostMessage(h,0x200,IntPtr.Zero,l); System.Threading.Thread.Sleep(80);
  PostMessage(h,0x201,(IntPtr)1,l); PostMessage(h,0x202,IntPtr.Zero,l);
  if(n==2){ System.Threading.Thread.Sleep(60); PostMessage(h,0x203,(IntPtr)1,l); PostMessage(h,0x202,IntPtr.Zero,l); } }
 [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern IntPtr SendMessageTimeout(IntPtr h, uint m, IntPtr w, string l, uint f, uint t, out IntPtr r);
 [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern IntPtr SendMessageTimeout(IntPtr h, uint m, IntPtr w, System.Text.StringBuilder l, uint f, uint t, out IntPtr r);
 [DllImport("user32.dll")] static extern int GetDlgCtrlID(IntPtr h);
 [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetClassName(IntPtr h, System.Text.StringBuilder s, int n);
 delegate bool EP(IntPtr h, IntPtr l);
 [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr h, EP p, IntPtr l);
 public static IntPtr Child(IntPtr dlg, string cls, int id){ IntPtr f=IntPtr.Zero; EnumChildWindows(dlg,(h,l)=>{ var b=new System.Text.StringBuilder(64); GetClassName(h,b,64); if(b.ToString()==cls && GetDlgCtrlID(h)==id){ f=h; return false; } return true; },IntPtr.Zero); return f; }
 [DllImport("user32.dll", EntryPoint="SendMessageW")] static extern IntPtr SendRaw(IntPtr h, uint m, IntPtr w, IntPtr l);
 public static void SetText(IntPtr h,string t){ SendRaw(h,0xB1,IntPtr.Zero,(IntPtr)(-1)); foreach(char c in t){ SendRaw(h,0x102,(IntPtr)c,(IntPtr)1); } }
 public static string GetText(IntPtr h){ IntPtr r; var b=new System.Text.StringBuilder(1024); SendMessageTimeout(h,0xD,(IntPtr)1024,b,2,5000,out r); return b.ToString(); }
 public static void CloseWin(IntPtr h){ PostMessage(h,0x10,IntPtr.Zero,IntPtr.Zero); }
 [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
 [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int n);
 public static void PushButton(IntPtr h){ PostMessage(h,0xF5,IntPtr.Zero,IntPtr.Zero); }
 public static void Wheel(IntPtr h,int x,int y,int d){ PostMessage(h,0x20A,(IntPtr)(d<<16),LP(x,y)); }
}
"@
[KU]::Aware()
$AE = [System.Windows.Automation.AutomationElement]
$TS = [System.Windows.Automation.TreeScope]
$CT = [System.Windows.Automation.ControlType]
$Any = [System.Windows.Automation.Condition]::TrueCondition

function Wins { $ids = @(Get-Process KakaoTalkUI -ErrorAction SilentlyContinue | ForEach-Object Id); if ($ids.Count) { $AE::RootElement.FindAll($TS::Children, $Any) | Where-Object { $ids -contains $_.Current.ProcessId } } }
function Win($name) { Wins | Where-Object { $_.Current.Name -eq $name } | Select-Object -First 1 }
# 채팅방 창. 이름이 다르게 붙은 창을 연 경우에는 그 창 번호로 찾음
function RoomWin {
  $ws = @(Wins); foreach ($w in $ws) { try { if ((Norm $w.Current.Name) -eq $RoomName) { return $w } } catch { } }
  foreach ($w in $ws) { try { if ($RoomHwnd -and [int]$w.Current.NativeWindowHandle -eq $RoomHwnd) { return $w } } catch { } }
  foreach ($w in $ws) { try { if ((Norm $w.Current.Name) -match $RoomTitleRx) { return $w } } catch { } }
}
function Unhide($w) { $h = [IntPtr]$w.Current.NativeWindowHandle; if ([KU]::IsIconic($h)) { [void][KU]::ShowWindow($h, 4); Start-Sleep 1 } }
function Find($root, $type, $rx) {
  if (-not $root) { return }
  $c = New-Object System.Windows.Automation.PropertyCondition($AE::ControlTypeProperty, $type)
  # 화면이 바뀌는 순간에는 윈도우가 읽기 오류를 낼 수 있어 다시 읽음
  for ($q = 1; $q -le 4; $q++) {
    try { $got = @($root.FindAll($TS::Descendants, $c) | Where-Object { $_.Current.Name -match $rx }); return $got }
    catch { if ($q -eq 4) { throw }; Start-Sleep -Milliseconds 250 }
  }
}
function WaitFor([scriptblock]$b, $sec, $what) {
  $end = (Get-Date).AddSeconds($sec)
  do { $r = & $b; if ($r) { return $r }; Start-Sleep -Milliseconds 300 } while ((Get-Date) -lt $end)
  throw "기다렸지만 나타나지 않음: $what"
}
# 안전장치: 이름에 아래 낱말이 있는 것은 어떤 경우에도 누르지 않음
$Forbidden = '전송|공유|삭제|나가기|초대|보이스톡|페이스톡|백업|만들기'
function Guard($e) { if (-not $e) { throw '누를 대상이 없음' }; if ($e.Current.Name -match $Forbidden) { throw "금지된 버튼: $($e.Current.Name)" } }
function Press($e) { Guard $e; $o = $null; if (-not $e.TryGetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern, [ref]$o)) { throw "누를 수 없음: $($e.Current.Name)" }; $o.Invoke() }
function Tap($hwnd, $e, $times) { Guard $e; $r = $e.Current.BoundingRectangle; [KU]::Click([IntPtr]$hwnd, [int]($r.X + $r.Width / 2), [int]($r.Y + $r.Height / 2), $times) }
function MenuHit($rx) { foreach ($w in Wins) { if ($w.Current.Name -eq '컨텍스트 메뉴') { $m = Find $w $CT::MenuItem $rx | Select-Object -First 1; if ($m) { return @{ win = $w; item = $m } } } } }

function OpenSub($subRx, $leafRx) {
  for ($try = 1; $try -le 4; $try++) {
    try {
      $rw = RoomWin; if (-not $rw) { throw '채팅방 창이 없음' }
      if (-not (MenuHit $subRx)) { Press (WaitFor { Find $rw $CT::Button '^더보기$' | Select-Object -First 1 } 5 '더보기 버튼') }
      $h = WaitFor { MenuHit $subRx } 4 "메뉴 $subRx"
      Start-Sleep -Milliseconds 300
      Tap $h.win.Current.NativeWindowHandle $h.item 1
      $l = WaitFor { MenuHit $leafRx } 4 "메뉴 $leafRx"
      Press $l.item
      return
    } catch { if ($try -eq 4) { throw }; Log "메뉴 다시 시도($try): $($_.Exception.Message)"; Start-Sleep 2 }
  }
}

function KakaoExe {
  $c = @((Join-Path $env:LOCALAPPDATA 'Programs\Kakao\KakaoTalk\bin\KakaoTalkUI.exe'), (Join-Path $env:LOCALAPPDATA 'Programs\Kakao\KakaoTalk\KakaoTalk.exe'))
  $c | Where-Object { Test-Path $_ } | Select-Object -First 1
}
function OpenList {
  # 카카오톡 주 창의 채팅 목록을 맨 위로
  if (-not (Win '카카오톡')) {
    $exe = KakaoExe
    if (-not $exe) { if (Get-Process KakaoTalk -ErrorAction SilentlyContinue) { throw '지원하지 않는 카카오톡 버전입니다. 카카오톡을 최신 버전으로 업데이트해 주세요' }; throw '카카오톡 PC판을 찾지 못했습니다. 최신 버전을 설치하고 로그인해 주세요' }
    Start-Process $exe
  }
  $main = WaitFor { Win '카카오톡' } 40 '카카오톡 창'
  $tab = WaitFor { Find (Win '카카오톡') $CT::TabItem '^채팅' | Select-Object -First 1 } 15 '채팅 탭 (카카오톡에 로그인되어 있는지 확인해 주세요)'
  Press $tab; Start-Sleep 1
  $mh = [IntPtr]$main.Current.NativeWindowHandle
  if ([KU]::IsIconic($mh)) { [void][KU]::ShowWindow($mh, 4); Start-Sleep 1; Press (Find $main $CT::TabItem '^채팅' | Select-Object -First 1); Start-Sleep 1 }
  # 목록이 안읽음 등 다른 분류로 되어 있으면 전체로
  $all = foreach ($t in $CT::TabItem, $CT::Button, $CT::RadioButton) { Find $main $t '^전체(,|$)' }
  $all = @($all) | Where-Object { $_ } | Select-Object -First 1
  if ($all) { try { Press $all; Start-Sleep -Milliseconds 700 } catch { } }
  $null = MoveList $main 'top'
  return $main
}
function RoomItems($main) { @(foreach ($e in @(Find $main $CT::ListItem '.')) { try { [pscustomobject]@{ name = (Norm $e.Current.Name); r = $e.Current.BoundingRectangle; e = $e } } catch { } }) }
function Sig($items) { (@($items) | ForEach-Object { '{0}@{1}' -f $_.name, $_.r.Y }) -join '|' }
# 채팅 목록을 움직임. 실제로 움직였으면 $true. 휠이 듣지 않으면 스크롤 막대로 옮김
function MoveList($main, $dir) {
  $mh = [IntPtr]$main.Current.NativeWindowHandle; $wr = $main.Current.BoundingRectangle
  $cx = [int]($wr.X + $wr.Width * 0.6); $cy = [int]($wr.Y + $wr.Height * 0.5)
  if ($dir -eq 'top') {
    $still = 0; $last = Sig (RoomItems $main)
    for ($k = 0; $k -lt 60 -and $still -lt 2; $k++) {
      for ($n = 0; $n -lt 5; $n++) { [KU]::Wheel($mh, $cx, $cy, 1200) }
      Start-Sleep -Milliseconds 300; $now = Sig (RoomItems $main); if ($now -eq $last) { $still++ } else { $still = 0 }; $last = $now
    }
    return $true
  }
  $before = Sig (RoomItems $main)
  foreach ($d in -360, -360, -720) {
    [KU]::Wheel($mh, $cx, $cy, $d)
    for ($n = 0; $n -lt 4; $n++) { Start-Sleep -Milliseconds 150; if ((Sig (RoomItems $main)) -ne $before) { Start-Sleep -Milliseconds 250; return $true } }
  }
  foreach ($sb in @(Find $main $CT::ScrollBar '')) {
    $o = $null
    if ($sb.Current.BoundingRectangle.Height -gt $sb.Current.BoundingRectangle.Width -and $sb.TryGetCurrentPattern([System.Windows.Automation.RangeValuePattern]::Pattern, [ref]$o)) {
      try { $c = $o.Current; $v = [Math]::Min($c.Maximum, $c.Value + ($c.Maximum - $c.Minimum) / 30); if ($v -gt $c.Value) { $o.SetValue($v); Start-Sleep -Milliseconds 400; if ((Sig (RoomItems $main)) -ne $before) { return $true } } } catch { }
    }
  }
  return $false
}

# 창 이름은 우리 방과 카카오톡 기본 창만 그대로 적고, 다른 채팅방 이름은 적지 않음
function WinNote($w) {
  try {
    $c = $w.Current; $n = Norm $c.Name; $r = $c.BoundingRectangle
    if ($n -notmatch '^(카카오톡|채팅방 서랍|컨텍스트 메뉴|저장 결과|다른 이름으로 저장|대화 내보내기.*)?$') { $n = if ($n.Contains($RoomName)) { "방 이름 포함 $($n.Length)자" } else { "다른 이름 $($n.Length)자" } }
    '[{0} | {1} | {2},{3} {4}x{5}]' -f $n, ($c.ClassName -replace '_QMLTYPE.*$', ''), [int]$r.X, [int]$r.Y, [int]$r.Width, [int]$r.Height
  } catch { '[읽지 못함]' }
}
function Handles { foreach ($w in @(Wins)) { try { [int]$w.Current.NativeWindowHandle } catch { } } }
# 방이 열렸는지. 창 이름이 방 이름과 달라도, 새로 뜬 창 안에 방 제목과 더보기 버튼이 있으면 그 방으로 봄
function Opened($old) {
  $w = RoomWin; if ($w) { return $w }
  foreach ($w in @(Wins)) {
    try {
      $h = [int]$w.Current.NativeWindowHandle
      if ($old -contains $h -or $w.Current.Name -match '^(카카오톡|컨텍스트 메뉴|채팅방 서랍)$') { continue }
      if ((Find $w $CT::Button '^더보기$') -and (Find $w $CT::Text $RoomTitleRx)) { $script:RoomHwnd = $h; Say '채팅방 창 이름이 방 이름과 달라 창 안의 제목으로 확인함'; return $w }
    } catch { }
  }
}
function CloseMenus { for ($z = 0; $z -lt 3; $z++) { $m = Win '컨텍스트 메뉴'; if (-not $m) { return }; [KU]::CloseWin([IntPtr]$m.Current.NativeWindowHandle); Start-Sleep -Milliseconds 300 } }
$WayName = @{ 1 = '두 번 누르기'; 2 = '왼쪽을 두 번 누르기'; 3 = '항목 실행'; 4 = '오른쪽 단추 메뉴'; 5 = '실제 마우스로 두 번 누르기' }
# 목록에서 찾은 방을 여러 방법으로 차례로 열어 봄. $hit 는 방 이름이 정확히 맞는 항목
function TryOpen($main, $hit) {
  $mh = [IntPtr]$main.Current.NativeWindowHandle; $old = @(Handles)
  $list = if ($Ways) { @($Ways.Split(',') | ForEach-Object { [int]$_ }) } else { @(@([int]$State.way, 1, 2, 3, 4, 5) | Where-Object { $_ } | Select-Object -Unique) }
  foreach ($way in $list) {
    $r = $hit.e.Current.BoundingRectangle; $cx = [int]($r.X + $r.Width / 2); $cy = [int]($r.Y + $r.Height / 2); $note = ''
    if ((Norm $hit.e.Current.Name) -notmatch $RoomItemRx) { Say '목록이 바뀌어 방을 다시 찾음'; return $false }
    try {
      switch ($way) {
        1 { [KU]::Click($mh, $cx, $cy, 2) }
        2 { [KU]::Click($mh, [int]($r.X + $r.Width * 0.3), $cy, 2) }
        3 {
          $o = $null; if ($hit.e.TryGetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern, [ref]$o)) { $o.Select(); Start-Sleep -Milliseconds 300 }
          $o = $null; if ($hit.e.TryGetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern, [ref]$o)) { $o.Invoke() } else { $note = '실행할 수 없는 항목' }
        }
        4 {
          CloseMenus; [KU]::Right($mh, $cx, $cy)
          try { $m = WaitFor { MenuHit '^(채팅방 )?열기(,|$)' } 2 '열기 메뉴'; Press $m.item } catch { $note = '열기 메뉴가 없음'; CloseMenus }
        }
        5 {
          $was = [KU]::IsTop($mh); [KU]::Top($mh, $true); Start-Sleep -Milliseconds 400
          try { $r = $hit.e.Current.BoundingRectangle; if (-not [KU]::RealDouble($mh, [int]($r.X + $r.Width / 2), [int]($r.Y + $r.Height / 2))) { $note = '다른 창에 가려졌거나 화면이 잠겨 누르지 못함' } }
          finally { if (-not $was) { [KU]::Top($mh, $false) } }
        }
      }
      if (-not $note) { [void](WaitFor { Opened $old } 4 '채팅방 창'); if ($State.way -ne $way) { $State.way = $way; SaveState }; Say "방 열기 성공: $($WayName[$way])"; return $true }
    } catch { $note = $_.Exception.Message }
    Say "방 열기 안 됨: $($WayName[$way]) ($note)"
  }
  # 왜 안 열리는지 다음에 알 수 있도록 상황을 기록
  try {
    $c = $hit.e.Current; $r = $c.BoundingRectangle; $pt = @($hit.e.GetSupportedPatterns() | ForEach-Object { $_.ProgrammaticName -replace 'PatternIdentifiers.Pattern', '' }) -join ','
    Say "점검: 항목 종류 $($c.ClassName -replace '_QMLTYPE.*$', ''), 동작 $pt, 자리 $([int]$r.X),$([int]$r.Y) $([int]$r.Width)x$([int]$r.Height), 배율 $([Math]::Round([KU]::K($mh) * 200))%, 그 자리의 창이 카카오톡인지 $([KU]::RootAt([int]($r.X + $r.Width / 2), [int]($r.Y + $r.Height / 2)) -eq $mh)"
    Say "점검: 창 $(@(Wins | ForEach-Object { WinNote $_ }) -join ' ')"
    Say "점검: 주 창의 버튼 $(@(Find $main $CT::Button '.' | ForEach-Object { $x = Norm $_.Current.Name; if ($x.Length -le 12) { $x } } | Select-Object -Unique -First 25) -join ' / ')"
  } catch { }
  throw "채팅방 창을 열지 못함. 카카오톡에서 '$RoomName' 방을 직접 열어 둔 채로 다시 눌러 주세요"
}
function OpenFromList {
  $main = OpenList
  $mh = [IntPtr]$main.Current.NativeWindowHandle; $dk = [KU]::K($mh); $seen = @{}; $moves = 0; $near = 0; $end = $false; $again = 0
  for ($k = 0; $k -lt 250; $k++) {
    $items = RoomItems $main; $wr = $main.Current.BoundingRectangle
    foreach ($e in $items) { $seen[$e.name] = 1 }
    # 이름 바로 뒤가 쉼표인 것(정확히 같은 이름)을 먼저, 없을 때만 띄어쓰기로 이어지는 것을 봄
    $hit = @($items | Where-Object { $_.name -match $RoomExactRx })
    if (-not $hit.Count) { $hit = @($items | Where-Object { $_.name -match $RoomItemRx }) }
    if ($hit.Count -gt 1) { throw '같은 이름의 방이 여러 개라 중단' }
    if ($hit.Count -eq 1) {
      $near++; $r = $hit[0].r; $mid = $r.Y + $r.Height / 2
      # 목록 가장자리에 걸치지 않고 다 보일 때 누름. 더 움직일 수 없으면 보이는 자리에서 누름
      if ($mid -gt $wr.Y + 170 * $dk -and ($mid -lt $wr.Bottom - 220 * $dk -or ($end -and $mid -lt $wr.Bottom - 30 * $dk))) {
        if (TryOpen $main $hit[0]) { return }
        if (++$again -lt 3) { continue }
        throw "채팅 목록이 계속 바뀌어 '$RoomName' 방을 열지 못함"
      }
    }
    if ($end) { break }
    if (MoveList $main 'down') { $moves++ } else { $end = $true }
  }
  $wr = $main.Current.BoundingRectangle
  throw "채팅 목록에서 '$RoomName' 방을 찾지 못함 (방 이름이 바뀌었다면 설정에서 고쳐 주세요) [본 방 $($seen.Count)개, 이동 $($moves)번, 걸침 $($near)번, 창 $([int]$wr.Width)x$([int]$wr.Height), 배율 $([Math]::Round($dk * 200))%]"
}
# 돌려주는 값: 이 프로그램이 방을 열었으면 $true (끝나면 다시 닫음)
function OpenRoom {
  $w = RoomWin; if ($w) { Unhide $w; return $false }
  try { OpenFromList | Out-Null; return $true }
  catch {
    $why = $_.Exception.Message
    if (-not $Ask -or -not (Get-Process KakaoTalkUI -ErrorAction SilentlyContinue)) { throw }
    # 화면에 안내를 띄우고 사용자가 직접 열어 주기를 기다림. 직접 연 방은 닫지 않음
    Say "직접 열어 주기를 기다림: $why"
    [Console]::Out.WriteLine("HELP`t$RoomName"); [Console]::Out.Flush()
    try { [void](WaitFor { RoomWin } $AskSec '직접 연 채팅방 창') } catch { throw $why } finally { [Console]::Out.WriteLine("HELP`t"); [Console]::Out.Flush() }
    Say '직접 연 채팅방 창으로 이어서 함'; Start-Sleep 1; return $false
  }
}

function CloseLeftovers {
  # 앞선 실행이 남긴 저장 창·안내 창·완료 창 정리 (안내 창이 저장 창 위에 있을 수 있어 여러 번)
  for ($z = 0; $z -lt 5; $z++) {
    $q = foreach ($w in @(Wins)) { Find $w $CT::Window '^(다른 이름으로 저장|저장 결과|대화 내보내기.*)$' }
    $q = @($q) | Where-Object { $_ } | Select-Object -Last 1
    if (-not $q) { return }
    if ($q.Current.ClassName -eq '#32770') { [KU]::CloseWin([IntPtr]$q.Current.NativeWindowHandle) }
    else { $c = Find $q $CT::Button '^닫기$' | Select-Object -First 1; if ($c) { Press $c } }
    Start-Sleep 1
  }
}

function ExportChat {
  $file = Join-Path $ChatDir ('대화_{0:yyyyMMdd_HHmmss}.txt' -f (Get-Date))
  OpenSub '^대화 내용' '^대화 내보내기'
  $dlg = WaitFor {
    foreach ($w in Wins) {
      if ($w.Current.ClassName -eq '#32770') { return $w }
      $q = Find $w $CT::Window '^다른 이름으로 저장$' | Select-Object -First 1; if ($q) { return $q }
    }
  } 10 '저장 창'
  $dh = [IntPtr]$dlg.Current.NativeWindowHandle
  $ed = WaitFor { $x = [KU]::Child($dh, 'Edit', 1001); if ($x -ne [IntPtr]::Zero) { $x } } 8 '파일 이름 칸'
  $ok = WaitFor { $x = [KU]::Child($dh, 'Button', 1); if ($x -ne [IntPtr]::Zero) { $x } } 8 '저장 버튼'
  [KU]::SetText($ed, $file); Start-Sleep -Milliseconds 400
  if ([KU]::GetText($ed) -ne $file) { throw '파일 이름을 넣지 못함' }
  [KU]::PushButton($ok)
  [void](WaitFor { (Test-Path -LiteralPath $file) -and (Get-Item -LiteralPath $file).Length -gt 0 } 30 '지정한 위치의 대화 파일')
  $size = -1; while ($size -ne (Get-Item -LiteralPath $file).Length) { $size = (Get-Item -LiteralPath $file).Length; Start-Sleep 1 }
  # 완료 창 닫기
  $done = WaitFor { foreach ($w in Wins) { if ($w.Current.Name -match '^대화 내보내기') { return $w }; $q = Find $w $CT::Window '^대화 내보내기' | Select-Object -First 1; if ($q) { return $q } } } 15 '내보내기 완료 창'
  Press (Find $done $CT::Button '^닫기$' | Select-Object -First 1)
  Log "대화 저장: $(Split-Path $file -Leaf) ($size 바이트)"
  return $file
}

function HashOf($path) { $f = Retry { [IO.File]::OpenRead($path) }; try { [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash($f)) } finally { $f.Dispose() } }
$KeyRx = '^KakaoTalk_(?:Video_)?(\d{8})_(\d{9})(?=[_.])'
$VideoRx = '\.(mp4|mov|avi|mkv|wmv|m4v|3gp|webm)$'
function KeyOf($name) { if ($name -match $KeyRx) { $Matches[1] + '_' + $Matches[2] } }
# 받은 기록에 쓰는 이름. 그 번호를 다른 방이 이미 쓰고 있으면 '번호@방'
function SlotOf($key) {
  $own = "${key}@$RoomSafe"; if ($State.done[$own]) { return $own }
  $g = $State.done[$key]; if (-not $g -or -not $g.room -or $g.room -eq $RoomSafe -or -not (Proven $g $key)) { return $key }
  return $own
}
# 기록에 적힌 방이 정말 그 사진을 가졌는지. 설치 전 기록을 이어받은 것은 방이 틀릴 수 있어, 사진이 남아 있을 때만 그 방 것으로 봄
function Proven($g, $key) {
  if (-not $g.kept) { return [bool]@($g.files | Where-Object { $_ -and (Test-Path -LiteralPath $_) }).Count }
  $d = Join-Path $Keep "$($g.room)\사진\$($key.Substring(0, 4))-$($key.Substring(4, 2))-$($key.Substring(6, 2))"
  return [bool]@(Get-ChildItem -LiteralPath $d -File -Filter "KakaoTalk_${key}_*" -ErrorAction SilentlyContinue).Count
}
function Mine($key) { [bool]$State.done[(SlotOf $key)] }
# 다른 방 것으로 적힌 파일과, 다른 방에서 받다가 등록하지 못한 파일. 이 방 것으로 쓰지 않음
$Stray = @{}
function Others {
  $m = @{}; foreach ($g in $State.done.Values) { if ($g.room -and $g.room -ne $RoomSafe) { foreach ($f in $g.files) { if ($f) { $m[$f] = 1 } } } }
  foreach ($f in $Stray.Keys) { if ($Stray[$f] -ne $RoomSafe) { $m[$f] = 1 } }
  return $m
}
# $fresh = 이 방에서 방금 저장해 새로 생긴 파일. 번호를 다른 방과 함께 쓰는 묶음은 이것만 이 방 것으로 봄
function LocalFiles($key, $fresh) {
  # (1) 같은 사본은 번호별로 하나만 셈
  $seen = @{}; $not = Others; $shared = (SlotOf $key) -ne $key
  Get-ChildItem -LiteralPath $RecvDir -File -ErrorAction SilentlyContinue | Where-Object { $_.Name -match "^KakaoTalk_(?:Video_)?${key}(?:_\d+)?(?: \(\d+\))?\.\w+$" -and $(if ($shared) { $fresh -contains $_.FullName } else { -not $not[$_.FullName] -or $fresh -contains $_.FullName }) } | Sort-Object { $_.Name.Length }, Name | ForEach-Object {
    $no = if ($_.Name -match "${key}_(\d+)") { $Matches[1] } else { '00' }; if (-not $seen[$no]) { $seen[$no] = $_.FullName } }
  $seen.Keys | Sort-Object | ForEach-Object { $seen[$_] }
}
# 돌려주는 값: 기록에 쓴 이름. 파일이 모자라면 빈 글
function Register($key, $n, $fresh) {
  $f = @(LocalFiles $key $fresh); if ($f.Count -lt $n) { return '' }
  $slot = SlotOf $key; $State.done[$slot] = @{ n = $n; files = $f; kept = $false; room = $RoomSafe; item = '' }; SaveState | Out-Null; return $slot
}
# 이름에 올라온 시각이 없는 파일(동영상): 날짜와 파일 이름으로 묶음 번호를 만들고, 내용이 이미 받은 것과 같으면 다시 등록하지 않음
function RegisterOther($files, $day, $n) {
  if (-not $files.Count -or ($n -gt 1 -and $files.Count -ne $n)) { return '' }
  $n = $files.Count
  $hs = @($files | ForEach-Object { (HashOf $_) } | Sort-Object) -join ','
  $md = [Security.Cryptography.MD5]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes("$RoomSafe|$hs"))
  $key = '{0:yyyyMMdd}_9{1:D8}' -f $day, ([BitConverter]::ToUInt32($md, 0) % 100000000)
  if (-not $State.done[$key]) { $State.done[$key] = @{ n = $n; files = @($files); kept = $false; room = $RoomSafe; item = '' }; SaveState }
  return $key
}

function ScanDrawer($dw) {
  $dk = [KU]::K([IntPtr]$dw.Current.NativeWindowHandle)
  $b = $dw.Current.BoundingRectangle
  $heads = @(Find $dw $CT::Text '^\d{4}\. \d{1,2}\. \d{1,2}$' | ForEach-Object { [pscustomobject]@{ y = $_.Current.BoundingRectangle.Y; d = [datetime]::ParseExact($_.Current.Name, 'yyyy. M. d', $null) } } | Sort-Object y)
  # 파일명이 아직 안 뜬 것은 이름이 비어 있으므로 이름이 아니라 종류로 찾음. 처음 보는 종류는 기록에 남김
  $sig = New-Object Collections.ArrayList
  $items = foreach ($e in @(Find $dw $CT::ListItem '')) {
    $cls = $e.Current.ClassName -replace '_QMLTYPE.*$', ''; if ($cls -notmatch 'DrawerContents') { continue }
    $r = $e.Current.BoundingRectangle; $nm = $e.Current.Name; $key = ''; $cnt = 1; $day = $null; [void]$sig.Add("$nm@$($r.Y)")
    $photo = $cls -match 'ContentsPhoto|ContentsImages'
    $video = -not $photo -and ($cls -match 'Video|Movie|Media' -or $nm -match '동영상' -or ($nm -split ', ')[0] -match $VideoRx)
    if (-not $photo -and -not $kinds[$cls]) { $kinds[$cls] = 1; Log "서랍 항목 종류: $cls (동영상 $video)" | Out-Null }
    if (-not $photo -and -not $video) { continue }
    if ($nm -match '(\d+)[장개]$') { $cnt = [int]$Matches[1] }
    $key = KeyOf $nm
    if ($key) { $day = [datetime]::ParseExact($key.Substring(0, 8), 'yyyyMMdd', $null) }
    else { $hd = $heads | Where-Object { $_.y -lt $r.Y } | Select-Object -Last 1; if ($hd) { $day = $hd.d } }
    [pscustomobject]@{ e = $e; name = $nm; key = $key; n = $cnt; day = $day; r = $r; video = $video; rid = ($e.GetRuntimeId() -join '.'); ok = ($r.Y -gt $b.Y + 410 * $dk -and $r.Y + 70 * $dk -lt $b.Bottom - 100 * $dk) }
  }
  return @{ heads = $heads; items = @($items); sig = ($sig -join '|') }
}

# 저장이 끝날 때까지 기다림. 받은 파일 폴더에 아무 변화가 없는 채로 오래 있으면 그만둠
$IdlePhoto = if ($env:KPS_IDLE) { [int]$env:KPS_IDLE } else { 120 }; $IdleVideo = if ($env:KPS_IDLE) { [int]$env:KPS_IDLE } else { 180 }
function WaitSaved($dw, $video) {
  $idle = if ($video) { $IdleVideo } else { $IdlePhoto }; $start = $last = Get-Date; $mark = ''; $told = @{}
  while ($true) {
    $rw = Find $dw $CT::Window '^저장 결과$' | Select-Object -First 1; if ($rw) { return $rw }
    $asks = $false
    try {   # 창이 막 닫히는 순간에는 읽기 오류가 날 수 있음
      foreach ($w in @(Wins) + @(Find $dw $CT::Window '')) {
        if ($w.Current.ClassName -eq '#32770') { $asks = $true; break }
        $n = "$($w.Current.Name)"; if ($n -match '저장|다운|알림|오류|만료' -and -not $told[$n]) { $told[$n] = 1; $tx = @(Find $w $CT::Text '.' | ForEach-Object { $_.Current.Name } | Select-Object -First 4) -join ' / '; Say "저장 중에 뜬 창: '$n' $tx" }
      }
    } catch { }
    if ($asks) { throw '저장할 곳을 묻는 창이 떠서 그만둠' }
    $fs = @(Get-ChildItem -LiteralPath $RecvDir -File -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 5)
    $m = ($fs | ForEach-Object { '{0}:{1}' -f $_.Name, $_.Length }) -join '|'
    if ($m -ne $mark) { $mark = $m; $last = Get-Date }
    if (((Get-Date) - $last).TotalSeconds -gt $idle -or ((Get-Date) - $start).TotalSeconds -gt 1200) { throw "기다렸지만 나타나지 않음: 저장 결과 ($([int]((Get-Date) - $start).TotalSeconds)초)" }
    Start-Sleep -Milliseconds 400
  }
}
function SaveOne($dw, $it) {
  $h = [IntPtr]$dw.Current.NativeWindowHandle; $dk = [KU]::K($h)
  $c = Find $dw $CT::Button '^선택 취소$' | Select-Object -First 1; if ($c) { Press $c; Start-Sleep -Milliseconds 500 }
  [KU]::Click($h, [int]($it.r.X + 33 * $dk), [int]($it.r.Y + 33 * $dk), 1)
  [void](WaitFor { Find $dw $CT::Text '^1개 선택$' | Select-Object -First 1 } 5 '사진 선택')
  Press (Find $dw $CT::Button '^저장$' | Select-Object -First 1)
  $rw = WaitSaved $dw $it.video
  $txt = WaitFor { Find $rw $CT::Text '저장 완료: \d+개' | Select-Object -First 1 } 10 '저장 결과 글'
  $good = 0; $bad = 0; if ($txt.Current.Name -match '저장 완료: (\d+)개') { $good = [int]$Matches[1] }; if ($txt.Current.Name -match '실패: (\d+)개') { $bad = [int]$Matches[1] }
  Press (Find $rw $CT::Button '^닫기$' | Select-Object -First 1); Start-Sleep -Milliseconds 500
  $c = Find $dw $CT::Button '^선택 취소$' | Select-Object -First 1; if ($c) { Press $c; Start-Sleep -Milliseconds 400 }
  return @{ good = $good; bad = $bad }
}
# 저장하다 멈춘 뒤 다음 것을 이어서 받을 수 있게 정리
function Recover($dw) {
  try { foreach ($w in @(Wins)) { if ($w.Current.ClassName -eq '#32770') { [KU]::CloseWin([IntPtr]$w.Current.NativeWindowHandle); Start-Sleep -Milliseconds 500 } }; CloseLeftovers | Out-Null } catch { }
  try { $c = Find $dw $CT::Button '^선택 취소$' | Select-Object -First 1; if ($c) { Press $c; Start-Sleep -Milliseconds 400 } } catch { }
}

$Warn = New-Object Collections.ArrayList
$kinds = @{}
function Unit($it) { if ($it.video) { "동영상 $($it.n)개" } else { "사진 $($it.n)장" } }
function ItemId($it) { '{0}|{1:yyyyMMdd}|{2}|{3}' -f $RoomSafe, $it.day, $(if ($it.video) { 'v' } else { 'p' }), $it.name }
# 받지 못한 것을 세어 둠. 세 번 실행하는 동안 계속 안 되면(기한 만료 등) 더 붙잡지 않고 넘어감
# 방마다 따로 셈. 1.3.0 까지는 묶음 번호만 적었으므로 그 기록도 이어서 셈
function FailId($id) { if ($id.Contains('|')) { $id } else { "${id}@$RoomSafe" } }
function FailCount($id) { $c = $State.fail[(FailId $id)]; if ($null -eq $c) { $c = $State.fail[$id] }; [int]$c }
function Failed($id, $msg) {
  if ($failNow[$id]) { [void]$Warn.Add("사진 저장 실패: $msg"); return }
  $failNow[$id] = 1; $c = 1 + (FailCount $id); $State.fail[(FailId $id)] = $c; SaveState
  if ($c -ge 3) { Say "건너뜀(세 번 실패): $msg" } else { [void]$Warn.Add("사진 저장 실패: $msg") }
}
function RecvList { $m = @{}; Get-ChildItem -LiteralPath $RecvDir -File -ErrorAction SilentlyContinue | ForEach-Object { $m[$_.Name] = "$($_.Length)|$($_.LastWriteTimeUtc.Ticks)" }; return $m }
function NewFiles($had) { Get-ChildItem -LiteralPath $RecvDir -File -ErrorAction SilentlyContinue | Where-Object { $had[$_.Name] -ne "$($_.Length)|$($_.LastWriteTimeUtc.Ticks)" -and $_.Extension -notin '.tmp', '.part', '.crdownload' } }
# 화면을 내린 만큼을 앞뒤로 같은 항목의 자리를 견주어 구함. 알 수 없으면 $null
function Shifted($a, $b) {
  $y = @{}; foreach ($h in $a.heads) { $y["h$($h.d)"] = $h.y }; foreach ($i in $a.items) { $y["$($i.rid)|$($i.name)"] = $i.r.Y }
  $c = @{}; foreach ($h in $b.heads) { $k = "h$($h.d)"; if ($y.ContainsKey($k)) { $d = [int]($y[$k] - $h.y); $c[$d] = 1 + $c[$d] } }
  foreach ($i in $b.items) { $k = "$($i.rid)|$($i.name)"; if ($y.ContainsKey($k)) { $d = [int]($y[$k] - $i.r.Y); $c[$d] = 1 + $c[$d] } }
  $m = $c.GetEnumerator() | Sort-Object Value -Descending | Select-Object -First 1; if ($m) { return $m.Key }
}
# $video 가 거짓이면 사진만, 참이면 동영상만 받음. 동영상에서 막혀도 사진은 이미 받아 둔 상태가 됨
function SavePhotos([datetime]$from, [bool]$video) {
  $old = Win '채팅방 서랍'; if ($old) { CloseDrawer; Start-Sleep 1 }
  OpenSub '^채팅방 서랍' '^사진/동영상'
  $dw = WaitFor { Win '채팅방 서랍' } 10 '채팅방 서랍'; Unhide $dw
  # 다른 방의 서랍이 열려 있지 않은지 확인
  [void](WaitFor { Find $dw $CT::Text $RoomTitleRx | Select-Object -First 1 } 10 '서랍의 채팅방 제목')
  try { [void](WaitFor { (ScanDrawer $dw).sig } 15 '서랍 사진 목록') } catch { if ($_.Exception.Message -notmatch '^기다렸지만') { throw }; Log '서랍에 사진이나 동영상이 보이지 않음'; CloseDrawer; return }
  $h = [IntPtr]$dw.Current.NativeWindowHandle; $b = $dw.Current.BoundingRectangle
  $wx = [int]($b.X + $b.Width * 0.7); $wy = [int]($b.Y + $b.Height * 0.65); $dk = [KU]::K($h)
  # 전에 내려 둔 자리에서 열릴 수 있어 맨 위로 올림
  $last = ''; for ($k = 0; $k -lt 60; $k++) { [KU]::Wheel($h, $wx, $wy, 1200); Start-Sleep -Milliseconds 250; $now = (ScanDrawer $dw).sig; if ($now -eq $last) { break }; $last = $now }
  $tried = @{}; $waited = $false; $same = 0; $prev = ''; $tries = 0; $stuck = 0
  # 이름에 시각이 없는 항목은 날짜·이름이 같은 것끼리 전에 받은 개수로 따지고, 이번에 받은 것은 목록에서의 자리로 기억함
  $before = @{}; foreach ($g in $State.done.Values) { if ($g.item) { $before[$g.item] = 1 + $before[$g.item] } }
  $off = 0; $spots = New-Object Collections.ArrayList; $dupe = @{}; $fail0 = @{} + $State.fail; $failNow = @{}; $s = $null; $moved = $null
  for ($step = 0; $step -lt 600; $step++) {
    $s = ScanDrawer $dw
    if ($moved) { $d = Shifted $moved $s; if ($null -eq $d) { $off += 100000 } else { $off += $d }; $moved = $null }
    $want = $null; $order = @{}; $total = @{}
    foreach ($it in $s.items) { if (-not $it.key -and $it.day) { $id = ItemId $it; $total[$id] = 1 + $total[$id] } }
    foreach ($it in $s.items) {
      if (-not $it.day -or $it.day -lt $from) { continue }
      if ($it.video -ne $video) { if ($it.video -and -not ($it.key -and (Mine $it.key))) { $script:SawVideo = $true }; continue }
      if ($it.key) {
        if (-not $it.ok -or $tried[$it.key]) { continue }
        if (Mine $it.key) { $tried[$it.key] = 1; continue }
        if (Register $it.key $it.n) { $tried[$it.key] = 1; Log "이미 받은 묶음 등록: $($it.key) $(Unit $it)"; continue }
        $tried[$it.key] = 1; if ((FailCount $it.key) -ge 3) { continue }
        $want = $it; break
      }
      $id = ItemId $it; $pos = [int]$order[$id]; $order[$id] = $pos + 1
      if (-not $it.ok -or (FailCount $id) -ge 3) { continue }
      $ay = $it.r.Y + $off; if (@($spots | Where-Object { [Math]::Abs($_.y - $ay) -lt 20 -and [Math]::Abs($_.x - $it.r.X) -lt 20 }).Count) { continue }
      # 그날 것이 모두 보이면 앞에서부터 (전체 - 전에 받은 수)개가 새 것. 일부만 보이면 전에 받은 것과 같은 것이 나올 때까지 받음
      $whole = @($s.heads | Where-Object { $_.d -eq $it.day }).Count -and @($s.heads | Where-Object { $_.d -lt $it.day }).Count
      # 전에 못 받은 것이 섞여 있으면 셈이 맞지 않으므로 모두 다시 봄
      if (-not $fail0[$id]) { if ($whole) { if ($pos -ge [int]$total[$id] - [int]$before[$id]) { continue } } elseif ($dupe[$id]) { continue } }
      $want = $it; break
    }
    if ($want) {
      if (-not $want.key -and -not $waited) { $waited = $true; Start-Sleep 2; continue }  # 이름이 늦게 뜨는 경우 한 번 기다림
      if (++$tries -gt 300) { [void]$Warn.Add('사진 저장 실패: 너무 많아 중단함. 다시 실행하면 이어서 받음'); break }
      $id = ItemId $want; $fid = if ($want.key) { $want.key } else { $id }; $what = "$('{0:yyyy-MM-dd}' -f $want.day) $(Unit $want)"
      [void]$spots.Add(@{ x = $want.r.X; y = $want.r.Y + $off })
      $had = RecvList; $keys0 = @{}; foreach ($k in $State.done.Keys) { $keys0[$k] = 1 }
      try { $res = SaveOne $dw $want; $stuck = 0 }
      catch {
        foreach ($f in @(NewFiles $had)) { $Stray[$f.FullName] = $RoomSafe }
        Failed $fid "$what $($_.Exception.Message)"; Recover $dw
        if (-not (Win '채팅방 서랍')) { throw '채팅방 서랍이 닫혀 중단함' }
        if (++$stuck -ge $(if ($video) { 2 } else { 4 })) { [void]$Warn.Add("사진 저장 실패: 잇따라 받지 못해 $(if ($video) { '동영상' } else { '사진' }) 받기를 멈춤"); break }
        continue
      }
      # 새로 생겼거나 내용이 바뀐 파일
      $files = @(NewFiles $had); $new = @($files | ForEach-Object FullName)
      $keys = @($files | ForEach-Object { KeyOf $_.Name } | Where-Object { $_ } | Sort-Object -Unique)
      $got = ''
      if ($res.bad -eq 0) {
        if ($want.key) { $got = Register $want.key $want.n $new }
        elseif ($keys.Count) { foreach ($k in $keys) { $x = if (Mine $k) { SlotOf $k } else { Register $k 1 $new }; if ($x) { $got = $x } } }
        elseif ($files.Count) { $got = RegisterOther @($files | ForEach-Object FullName) $want.day $want.n }
        elseif ($res.good) {
          # 저장했다는데 새 파일이 없으면 전에 받은 것. 저장한 뒤 뜬 이름으로 확인하고, 이름이 없으면 그날 받은 파일이 있는지 봄
          Start-Sleep -Milliseconds 500
          $nm = @((ScanDrawer $dw).items | Where-Object { [Math]::Abs($_.r.Y - $want.r.Y) -lt 20 -and [Math]::Abs($_.r.X - $want.r.X) -lt 20 -and $_.key }) | Select-Object -First 1
          $not = Others
          if ($nm) { $got = if (Mine $nm.key) { SlotOf $nm.key } else { Register $nm.key $nm.n } }
          elseif (@(Get-ChildItem -LiteralPath $RecvDir -File -ErrorAction SilentlyContinue | Where-Object { -not $not[$_.FullName] } | Where-Object { $_.Name.Contains(('{0:yyyyMMdd}' -f $want.day)) -or $_.LastWriteTime.Date -eq $want.day -or $_.CreationTime.Date -eq $want.day }).Count) { $got = '-' }
        }
      }
      if ($got) {
        if ($keys0[$got] -or $got -eq '-') { $dupe[$id] = 1; Log "전에 받은 것: $what" } else { Log "저장: $what $(@($files | ForEach-Object Name)[0])" }
        if ($want.key -and (FailCount $fid)) { $State.fail.Remove($fid); $State.fail.Remove((FailId $fid)); SaveState }
      }
      else { foreach ($f in $new) { $Stray[$f] = $RoomSafe }; Failed $fid "$what 성공 $($res.good) / 실패 $($res.bad) / 새 파일 $($files.Count)" }
      if (-not $want.key -and $got -and $got -ne '-' -and -not $keys0[$got]) {
        # 저장한 뒤에도 이름이 뜨지 않는 것은 다음 실행 때 셀 수 있게 적어 둠
        Start-Sleep -Milliseconds 500
        $left = @((ScanDrawer $dw).items | Where-Object { -not $_.key -and $_.day -and (ItemId $_) -eq $id }).Count
        if ($left -ge [int]$total[$id]) { $State.done[$got].item = $id; SaveState }
      }
      continue
    }
    if ($s.heads | Where-Object { $_.d -lt $from -and $_.y -lt $b.Bottom - 100 * $dk }) { break }
    if ($s.sig -eq $prev) { if (++$same -ge 5) { break } } else { $same = 0; $prev = $s.sig }
    $moved = $s; [KU]::Wheel($h, $wx, $wy, -240); Start-Sleep -Milliseconds 700
  }
  $kind = "|$(if ($video) { 'v' } else { 'p' })|"
  foreach ($id in @($fail0.Keys)) { if ($id.StartsWith("$RoomSafe|") -and $id.Contains($kind) -and -not $failNow[$id] -and $fail0[$id] -lt 3) { $State.fail.Remove($id); SaveState } }
  CloseDrawer
}
function CloseDrawer { try { $dx = Win '채팅방 서랍'; if ($dx) { Press (Find $dx $CT::Button '^닫기$' | Where-Object { $_.Current.ClassName -match '^ControlButton' } | Select-Object -First 1); Start-Sleep -Milliseconds 700 } } catch { } }

function CopyChecked($src, $dstDir, $name) {
  New-Item -ItemType Directory -Force $dstDir | Out-Null
  $dst = Join-Path $dstDir $name; $hs = (HashOf $src)
  if (Test-Path -LiteralPath $dst) { if ((HashOf $dst) -eq $hs) { return }; throw "보관 폴더에 내용이 다른 같은 이름의 파일이 있음: $name" }
  Retry { Copy-Item -LiteralPath $src "$dst.part" -Force }; if ((HashOf "$dst.part") -ne $hs) { throw "복사 확인 실패: $name" }
  Retry { Move-Item -LiteralPath "$dst.part" $dst }
}
function KeepFiles {
  # 받은 사진을 보관 폴더에 방·날짜별로 복사
  $c = 0
  foreach ($key in @($State.done.Keys)) {
    $g = $State.done[$key]; if ($g.kept) { continue }; $no0 = ($key -split '@')[0]
    $day = $key.Substring(0, 4) + '-' + $key.Substring(4, 2) + '-' + $key.Substring(6, 2)
    $gone = @($g.files | Where-Object { -not (Test-Path -LiteralPath $_) })
    if ($gone.Count) { Log "주의: 받은 파일이 없어 보관하지 못함: $key" }
    else { try {
      $i = 0
      foreach ($f in $g.files) {
        # 보관할 때는 이름을 KakaoTalk_묶음번호_순번 으로 맞춤
        $leaf = Split-Path $f -Leaf; $no = if ($leaf -match "${no0}_(\d+)") { $Matches[1] } else { '{0:D2}' -f $i }
        CopyChecked $f (Join-Path $Keep "$($g.room)\사진\$day") "KakaoTalk_${no0}_$no$([IO.Path]::GetExtension($leaf))"; $c++; $i++
      }
    } catch { Log "주의: 보관 폴더에 넣지 못해 다음에 다시 함: $key $($_.Exception.Message)"; $script:code = 2; continue } }
    $g.kept = $true; SaveState
  }
  if ($c) { Log "보관 폴더에 복사: $c 개" }
  # 내보낸 대화는 최근 10개만 남김 (이 프로그램이 만든 파일)
  Get-ChildItem -LiteralPath $ChatDir -Filter '대화_*.txt' | Sort-Object Name -Descending | Select-Object -Skip 10 | ForEach-Object { try { Remove-Item -LiteralPath $_.FullName } catch { } }
}

function CloseRoomUi($wasOpened) {
  try { CloseLeftovers } catch { }; CloseDrawer; try { CloseMenus } catch { }
  try { if ($wasOpened -eq $true) { $rw = RoomWin; if ($rw) { Press (Find $rw $CT::Button '^닫기$' | Where-Object { $_.Current.ClassName -match '^ControlButton' } | Select-Object -First 1); Start-Sleep 1 } } } catch { }
}

$code = 0
if ($ListRooms) {
  try {
    $main = @(OpenList)[-1]; $seen = @{}
    for ($k = 0; $k -lt 120; $k++) {
      foreach ($e in @(Find $main $CT::ListItem '^(팀채팅|그룹채팅|단체채팅|일반채팅|오픈채팅|채팅)[^,]*, ')) {
        $p = $e.Current.Name -split ', '; if ($p.Count -ge 2 -and -not $seen[$p[1]]) { $seen[$p[1]] = 1; Write-Output "ROOM`t$($p[0])`t$($p[1])" }
      }
      if (-not (MoveList $main 'down')) { break }
    }
  } catch { Log "오류 [방 목록]: $($_.Exception.Message)"; $code = 1 }
  $mutex.ReleaseMutex(); exit $code
}
# 확인을 시작할 날. 마지막 성공 전날, 성공한 적이 없으면 처음 해 본 날(일주일 안). 빠진 것이 있다는 날($bk)이 더 이르면 그날
function StartDay($n, $bk) {
  $d = $Today; if ($Since) { $d = [datetime]$Since } elseif ($State.rooms[$n]) { $d = ([datetime]$State.rooms[$n]).Date.AddDays(-1) } elseif ($State.begin[$n]) { $d = ([datetime]$State.begin[$n]).Date; if ($d -lt $Today.AddDays(-7)) { $d = $Today.AddDays(-7) } }
  if ($bk -and [datetime]$bk -lt $d) { $d = [datetime]$bk }
  return $d
}
$BackList = @("$Back".Split('|')); $ix = -1
foreach ($n in $RoomList) {
  $opened = $false; $Warn.Clear(); $SawVideo = $false; $ix++
  try {
    UseRoom $n
    $from = StartDay $n $(if ($ix -lt $BackList.Count) { $BackList[$ix] })
    if (-not $OpenOnly -and -not $State.begin[$n]) { $State.begin[$n] = '{0:yyyy-MM-dd}' -f $from; SaveState }
    Log ('시작 [{0}] - {1:yyyy-MM-dd} 이후 확인' -f $n, $from)
    $opened = @(OpenRoom)[-1]
    if ($OpenOnly) { Log "방 확인: $n"; continue }
    CloseLeftovers
    ExportChat | Where-Object { $_ -match '^\d{4}-' }
    # 사진을 먼저 받아 보관까지 끝낸 뒤 동영상을 받음
    try { SavePhotos $from $false | Where-Object { $_ -match '^\d{4}-' } } finally { KeepFiles }
    if ($SawVideo -and -not $NoVideo) { Log '사진은 끝. 이어서 동영상을 확인함'; try { SavePhotos $from $true | Where-Object { $_ -match '^\d{4}-' } } catch { [void]$Warn.Add("사진 저장 실패: 동영상을 받지 못함 $($_.Exception.Message)") } finally { KeepFiles } }
    foreach ($w in $Warn) { Log "주의: $w" }
    if ($Warn | Where-Object { $_ -match '^사진 저장 실패' }) { $code = 2 } else { $State.rooms[$n] = (Get-Date).ToString('s'); SaveState }
  } catch { Log "오류 [$n]: $($_.Exception.Message) [줄 $($_.InvocationInfo.ScriptLineNumber)]"; $code = 1 }
  finally { CloseRoomUi $opened }
}
$mutex.ReleaseMutex()
exit $code
