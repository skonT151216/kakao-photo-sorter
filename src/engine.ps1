# 카카오톡 PC판에서 대화와 사진을 저장만 하는 부분 (메시지 전송·공유·삭제 기능 없음)
#   -Rooms "방1|방2"  -Keep 보관폴더  -Since 날짜   : 저장
#   -OpenOnly                                       : 방을 찾아 열 수 있는지만 확인
#   -ListRooms                                      : 채팅 목록의 방 이름 출력
param([string]$Rooms, [string]$Keep, [string]$Since, [switch]$ListRooms, [switch]$OpenOnly)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$HomeDir = Join-Path $env:USERPROFILE 'KakaoPhotoSorter'
$RecvDir = Join-Path ([Environment]::GetFolderPath('MyDocuments')) '카카오톡 받은 파일'
New-Item -ItemType Directory -Force $HomeDir | Out-Null
function UseRoom($n) {
  $script:RoomName = $n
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

function Log($m) { $l = '{0:yyyy-MM-dd HH:mm:ss} {1}' -f (Get-Date), $m; [IO.File]::AppendAllText($LogFile, $l + "`r`n", [Text.Encoding]::UTF8); Write-Output $l }

# 상태: done = 묶음별 저장 기록
$State = @{ rooms = @{}; done = @{} }   # rooms = 방별 마지막 성공 시각, '_분류' = 드라이브 넣기 성공 시각
if (Test-Path $StateFile) {
  $j = [IO.File]::ReadAllText($StateFile, [Text.Encoding]::UTF8) | ConvertFrom-Json
  if ($j.rooms) { foreach ($p in $j.rooms.PSObject.Properties) { $State.rooms[$p.Name] = [string]$p.Value } }
  foreach ($p in $j.done.PSObject.Properties) { $State.done[$p.Name] = @{ n = [int]$p.Value.n; files = @($p.Value.files); kept = [bool]$p.Value.kept; room = [string]$p.Value.room } }
}
function SaveState { $tmp = "$StateFile.tmp"; [IO.File]::WriteAllText($tmp, ($State | ConvertTo-Json -Depth 6), [Text.Encoding]::UTF8); Move-Item -Force $tmp $StateFile }

$Today = (Get-Date).Date
$mutex = New-Object Threading.Mutex($false, 'KakaoPhotoSorterEngine')
if (-not $mutex.WaitOne(0)) { Log '이미 실행 중이라 끝냄'; exit 5 }

Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
Add-Type @"
using System; using System.Runtime.InteropServices;
public static class KU {
 [StructLayout(LayoutKind.Sequential)] public struct PT { public int X; public int Y; }
 [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
 [DllImport("user32.dll")] static extern bool SetProcessDpiAwarenessContext(IntPtr v);
 [DllImport("user32.dll")] static extern uint GetDpiForWindow(IntPtr h);
 public static void Aware(){ try { if(SetProcessDpiAwarenessContext((IntPtr)(-4))) return; } catch {} SetProcessDPIAware(); }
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
      $rw = Win $RoomName; if (-not $rw) { throw '채팅방 창이 없음' }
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
function RoomItems($main) { @(foreach ($e in @(Find $main $CT::ListItem '.')) { try { [pscustomobject]@{ name = $e.Current.Name; r = $e.Current.BoundingRectangle; e = $e } } catch { } }) }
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

function OpenRoom {
  if (Win $RoomName) { return $false }
  $main = OpenList
  $mh = [IntPtr]$main.Current.NativeWindowHandle; $dk = [KU]::K($mh); $seen = @{}; $moves = 0; $near = 0; $end = $false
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
        for ($c = 0; $c -lt 3; $c++) {
          [KU]::Click($mh, [int]($r.X + $r.Width / 2), [int]$mid, 2)
          try { [void](WaitFor { Win $RoomName } 5 "채팅방 창 '$RoomName'"); return $true } catch { if ($c -eq 2) { throw } }
          $r = $hit[0].e.Current.BoundingRectangle; $mid = $r.Y + $r.Height / 2
        }
      }
    }
    if ($end) { break }
    if (MoveList $main 'down') { $moves++ } else { $end = $true }
  }
  $wr = $main.Current.BoundingRectangle
  throw "채팅 목록에서 '$RoomName' 방을 찾지 못함 (방 이름이 바뀌었다면 설정에서 고쳐 주세요) [본 방 $($seen.Count)개, 이동 $($moves)번, 걸침 $($near)번, 창 $([int]$wr.Width)x$([int]$wr.Height), 배율 $([Math]::Round($dk * 200))%]"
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
  [void](WaitFor { (Test-Path $file) -and (Get-Item $file).Length -gt 0 } 30 '지정한 위치의 대화 파일')
  $size = -1; while ($size -ne (Get-Item $file).Length) { $size = (Get-Item $file).Length; Start-Sleep 1 }
  # 완료 창 닫기
  $done = WaitFor { foreach ($w in Wins) { if ($w.Current.Name -match '^대화 내보내기') { return $w }; $q = Find $w $CT::Window '^대화 내보내기' | Select-Object -First 1; if ($q) { return $q } } } 15 '내보내기 완료 창'
  Press (Find $done $CT::Button '^닫기$' | Select-Object -First 1)
  Log "대화 저장: $(Split-Path $file -Leaf) ($size 바이트)"
  return $file
}

function LocalFiles($key) {
  # (1) 같은 사본은 번호별로 하나만 셈
  $seen = @{}
  Get-ChildItem -LiteralPath $RecvDir -File -ErrorAction SilentlyContinue | Where-Object { $_.Name -match "^KakaoTalk_${key}_(\d+)(?: \(\d+\))?\.\w+$" } | Sort-Object { $_.Name.Length }, Name | ForEach-Object {
    $null = $_.Name -match "^KakaoTalk_${key}_(\d+)"; if (-not $seen[$Matches[1]]) { $seen[$Matches[1]] = $_.FullName } }
  $seen.Keys | Sort-Object | ForEach-Object { $seen[$_] }
}
function Register($key, $n) {
  $f = @(LocalFiles $key); if ($f.Count -lt $n) { return $false }
  $State.done[$key] = @{ n = $n; files = $f; kept = $false; room = $RoomSafe }; SaveState; return $true
}

function ScanDrawer($dw) {
  $dk = [KU]::K([IntPtr]$dw.Current.NativeWindowHandle)
  $b = $dw.Current.BoundingRectangle
  $heads = @(Find $dw $CT::Text '^\d{4}\. \d{1,2}\. \d{1,2}$' | ForEach-Object { [pscustomobject]@{ y = $_.Current.BoundingRectangle.Y; d = [datetime]::ParseExact($_.Current.Name, 'yyyy. M. d', $null) } } | Sort-Object y)
  # 파일명이 아직 안 뜬 낱장 사진은 이름이 비어 있으므로 이름이 아니라 종류로 찾음
  $items = foreach ($e in @(Find $dw $CT::ListItem '' | Where-Object { $_.Current.ClassName -match 'ContentsPhoto|ContentsImages' })) {
    $r = $e.Current.BoundingRectangle; $nm = $e.Current.Name; $key = ''; $cnt = 1; $day = $null
    if ($nm -match '(\d+)장$') { $cnt = [int]$Matches[1] }
    if ($nm -match '^KakaoTalk_(\d{8})_(\d{9})_') { $key = $Matches[1] + '_' + $Matches[2]; $day = [datetime]::ParseExact($Matches[1], 'yyyyMMdd', $null) }
    else { $hd = $heads | Where-Object { $_.y -lt $r.Y } | Select-Object -Last 1; if ($hd) { $day = $hd.d } }
    [pscustomobject]@{ e = $e; name = $nm; key = $key; n = $cnt; day = $day; r = $r; ok = ($r.Y -gt $b.Y + 410 * $dk -and $r.Y + 70 * $dk -lt $b.Bottom - 100 * $dk) }
  }
  return @{ heads = $heads; items = @($items) }
}

function SaveOne($dw, $it) {
  $h = [IntPtr]$dw.Current.NativeWindowHandle; $dk = [KU]::K($h)
  $c = Find $dw $CT::Button '^선택 취소$' | Select-Object -First 1; if ($c) { Press $c; Start-Sleep -Milliseconds 500 }
  [KU]::Click($h, [int]($it.r.X + 33 * $dk), [int]($it.r.Y + 33 * $dk), 1)
  [void](WaitFor { Find $dw $CT::Text '^1개 선택$' | Select-Object -First 1 } 5 '사진 선택')
  Press (Find $dw $CT::Button '^저장$' | Select-Object -First 1)
  $rw = WaitFor { Find $dw $CT::Window '^저장 결과$' | Select-Object -First 1 } 180 '저장 결과'
  $txt = WaitFor { Find $rw $CT::Text '저장 완료: \d+개' | Select-Object -First 1 } 10 '저장 결과 글'
  $null = $txt.Current.Name -match '저장 완료: (\d+)개 / 실패: (\d+)개'; $good = [int]$Matches[1]; $bad = [int]$Matches[2]
  Press (Find $rw $CT::Button '^닫기$' | Select-Object -First 1); Start-Sleep -Milliseconds 500
  $c = Find $dw $CT::Button '^선택 취소$' | Select-Object -First 1; if ($c) { Press $c; Start-Sleep -Milliseconds 400 }
  return @{ good = $good; bad = $bad }
}

$Warn = New-Object Collections.ArrayList
function SavePhotos([datetime]$from) {
  OpenSub '^채팅방 서랍' '^사진/동영상'
  $dw = WaitFor { Win '채팅방 서랍' } 10 '채팅방 서랍'
  # 다른 방의 서랍이 열려 있지 않은지 확인
  [void](WaitFor { Find $dw $CT::Text $RoomTitleRx | Select-Object -First 1 } 10 '서랍의 채팅방 제목')
  [void](WaitFor { (ScanDrawer $dw).items.Count } 15 '서랍 사진 목록')
  $h = [IntPtr]$dw.Current.NativeWindowHandle; $b = $dw.Current.BoundingRectangle
  $wx = [int]($b.X + $b.Width * 0.7); $wy = [int]($b.Y + $b.Height * 0.65); $dk = [KU]::K($h)
  $tried = @{}; $waited = @{}; $blank = @{}; $new = 0; $same = 0; $prev = ''
  for ($step = 0; $step -lt 300; $step++) {
    $s = ScanDrawer $dw
    $want = $null
    foreach ($it in $s.items) {
      if (-not $it.ok -or -not $it.day -or $it.day -lt $from) { continue }
      $id = if ($it.key) { $it.key } else { '{0:yyyyMMdd}|{1}' -f $it.day, $it.name }
      if ($tried[$id]) { continue }
      if ($it.key -and $State.done[$it.key]) { $tried[$id] = 1; continue }
      if ($it.key -and (Register $it.key $it.n)) { $tried[$id] = 1; Log "이미 받은 묶음 등록: $($it.key) $($it.n)장"; continue }
      # 파일명이 없는 것은 저장하고 나면 이름이 뜨므로, 같은 날 같은 모양이 여러 개여도 차례로 처리 (최대 12번)
      if (-not $it.key) { if (++$blank[$id] -gt 12) { $tried[$id] = 1; [void]$Warn.Add("사진 저장 실패: $id 이름이 계속 뜨지 않음"); continue }; $want = $it; break }
      $want = $it; $tried[$id] = 1; break
    }
    if ($want) {
      if (-not $want.key -and -not $waited[$want.name]) { $waited[$want.name] = 1; Start-Sleep 2; continue }  # 이름이 늦게 뜨는 경우 한 번 기다림
      $t0 = (Get-Date).AddSeconds(-2)
      $res = SaveOne $dw $want
      if ($want.key) { $keys = @($want.key) }
      else {
        # 파일명이 안 보이는 묶음: 방금 생긴 파일로 묶음 이름을 알아냄
        $keys = @(Get-ChildItem -LiteralPath $RecvDir -File | Where-Object { $_.CreationTime -ge $t0 -and $_.Name -match '^KakaoTalk_(\d{8}_\d{9})_' } | ForEach-Object { $null = $_.Name -match '^KakaoTalk_(\d{8}_\d{9})_'; $Matches[1] } | Sort-Object -Unique)
      }
      if ($res.bad -eq 0 -and $keys.Count -eq 1 -and (Register $keys[0] $want.n)) { $new += $res.good; Log "사진 저장: $($keys[0]) $($want.n)장" }
      else { [void]$Warn.Add("사진 저장 실패: $('{0:yyyy-MM-dd}' -f $want.day) $($want.name) 성공 $($res.good) / 실패 $($res.bad)") }
      continue
    }
    if ($s.heads | Where-Object { $_.d -lt $from -and $_.y -lt $b.Bottom - 100 * $dk }) { break }
    $sig = ($s.items | ForEach-Object { '{0}@{1}' -f $_.name, $_.r.Y }) -join '|'
    if ($sig -eq $prev) { if (++$same -ge 3) { break } } else { $same = 0; $prev = $sig }
    [KU]::Wheel($h, $wx, $wy, -240); Start-Sleep -Milliseconds 700
  }
  Press (Find $dw $CT::Button '^닫기$' | Where-Object { $_.Current.BoundingRectangle.Y -lt $b.Y + 60 * $dk } | Select-Object -First 1)
  return $new
}

function CopyChecked($src, $dstDir, $name) {
  New-Item -ItemType Directory -Force $dstDir | Out-Null
  $dst = Join-Path $dstDir $name; $hs = (Get-FileHash -LiteralPath $src).Hash
  if (Test-Path -LiteralPath $dst) { if ((Get-FileHash -LiteralPath $dst).Hash -eq $hs) { return }; throw "보관 폴더에 내용이 다른 같은 이름의 파일이 있음: $name" }
  Copy-Item -LiteralPath $src "$dst.part"; if ((Get-FileHash -LiteralPath "$dst.part").Hash -ne $hs) { throw "복사 확인 실패: $name" }
  Move-Item -LiteralPath "$dst.part" $dst
}
function KeepFiles {
  # 받은 사진을 보관 폴더에 방·날짜별로 복사
  $c = 0
  foreach ($key in @($State.done.Keys)) {
    $g = $State.done[$key]; if ($g.kept) { continue }
    $day = $key.Substring(0, 4) + '-' + $key.Substring(4, 2) + '-' + $key.Substring(6, 2)
    $gone = @($g.files | Where-Object { -not (Test-Path -LiteralPath $_) })
    if ($gone.Count) { Log "주의: 받은 파일이 없어 보관하지 못함: $key" }
    else { foreach ($f in $g.files) { CopyChecked $f (Join-Path $Keep "$($g.room)\사진\$day") ((Split-Path $f -Leaf) -replace ' \(\d+\)(?=\.\w+$)', ''); $c++ } }
    $g.kept = $true; SaveState
  }
  if ($c) { Log "보관 폴더에 복사: 사진 $c 장" }
  # 내보낸 대화는 최근 10개만 남김 (이 프로그램이 만든 파일)
  Get-ChildItem $ChatDir -Filter '대화_*.txt' | Sort-Object Name -Descending | Select-Object -Skip 10 | Remove-Item
}

function CloseRoomUi($wasOpened) {
  try { CloseLeftovers; $dx = Win '채팅방 서랍'; if ($dx) { Press (Find $dx $CT::Button '^닫기$' | Where-Object { $_.Current.ClassName -eq 'ControlButton' } | Select-Object -First 1); Start-Sleep 1 } } catch { }
  try { if ($wasOpened -eq $true) { $rw = Win $RoomName; if ($rw) { Press (Find $rw $CT::Button '^닫기$' | Where-Object { $_.Current.ClassName -eq 'ControlButton' } | Select-Object -First 1); Start-Sleep 1 } } } catch { }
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
foreach ($n in $RoomList) {
  $opened = $false; $Warn.Clear()
  try {
    UseRoom $n
    $from = if ($Since) { [datetime]$Since } elseif ($State.rooms[$n]) { ([datetime]$State.rooms[$n]).Date.AddDays(-1) } else { $Today }
    Log ('시작 [{0}] - {1:yyyy-MM-dd} 이후 확인' -f $n, $from)
    $opened = @(OpenRoom)[-1]
    if ($OpenOnly) { Log "방 확인: $n"; continue }
    CloseLeftovers
    ExportChat | Where-Object { $_ -match '^\d{4}-' }
    SavePhotos $from | Where-Object { $_ -match '^\d{4}-' }
    KeepFiles
    foreach ($w in $Warn) { Log "주의: $w" }
    if ($Warn | Where-Object { $_ -match '^사진 저장 실패' }) { $code = 2 } else { $State.rooms[$n] = (Get-Date).ToString('s'); SaveState }
  } catch { Log "오류 [$n]: $($_.Exception.Message) [줄 $($_.InvocationInfo.ScriptLineNumber)]"; $code = 1 }
  finally { CloseRoomUi $opened }
}
$mutex.ReleaseMutex()
exit $code
