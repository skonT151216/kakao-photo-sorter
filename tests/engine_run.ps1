# engine.ps1 의 저장·보관 흐름을 카카오톡 화면 없이 돌림 (화면을 읽고 누르는 부분만 가짜). test_rooms.py 가 부름
# 진짜 창으로 하는 시험은 test_save.py. 이 파일은 받은 파일 폴더와 프로필을 인자로 받은 임시 폴더로만 씀
param([string]$Engine, [string]$Recv, [string]$Data, [string]$Rooms, [string]$Keep, [string]$Since, [string]$Back)
$ErrorActionPreference = 'Stop'; $RecvDir = $Recv; $OpenOnly = $NoVideo = $Ask = $ListRooms = [switch]$false; $Ways = ''
Add-Type 'using System; public static class KU { public static double K(IntPtr h){ return 0.5; } public static void Wheel(IntPtr h,int x,int y,int d){} public static void Click(IntPtr h,int x,int y,int n){} public static void CloseWin(IntPtr h){} }'
$err = $null; $tok = $null; $ast = [Management.Automation.Language.Parser]::ParseFile($Engine, [ref]$tok, [ref]$err); if ($err.Count) { throw "문법 오류 $($err[0].Message)" }
# 창·자동화 부품을 쓰는 첫머리와 끝내기만 빼고 그대로 실행
$skip = '^(Add-Type|\[KU\]|\$RecvDir|\$ErrorActionPreference|\$mutex|\$free|try \{ \$free|if \(-not \$free|\$AE|\$TS|\$CT|\$Any|exit|if \(\$ListRooms|function (Wins|Win|RoomWin|Unhide|Find|OpenSub|OpenRoom|CloseLeftovers|ExportChat|ScanDrawer|WaitSaved|SaveOne|Recover|CloseDrawer|CloseRoomUi)\b)'
$body = @($ast.EndBlock.Statements | ForEach-Object { $_.Extent.Text } | Where-Object { $_ -notmatch $skip }) -join "`n"
$World = [IO.File]::ReadAllText($Data, [Text.Encoding]::UTF8) | ConvertFrom-Json; $Got = @{}
function Box($x, $y, $w, $h) { [pscustomobject]@{ X = $x; Y = $y; Width = $w; Height = $h; Bottom = $y + $h } }
$Drawer = [pscustomobject]@{ Current = [pscustomobject]@{ NativeWindowHandle = 1; BoundingRectangle = (Box 0 0 800 2000) } }; $script:open = $false
function Start-Sleep { }
function Win($n) { if ($n -eq '채팅방 서랍' -and $script:open) { $Drawer } }
function Unhide($w) { }
function Find { $true }
function OpenSub { $script:open = $true }
function OpenRoom { if ($World.closed -contains $RoomName) { throw '채팅방 창을 열지 못함' }; $true }
function CloseLeftovers { }
function CloseDrawer { $script:open = $false }
function CloseRoomUi { $script:open = $false }
function Recover { }
function ExportChat { [IO.File]::WriteAllText((Join-Path $ChatDir ('대화_{0:yyyyMMdd_HHmmss}.txt' -f (Get-Date))), $World.rooms.$RoomName.chat, [Text.Encoding]::UTF8) }
function ScanDrawer {
  $y = 300; $i = 0
  $items = foreach ($m in $World.rooms.$RoomName.items) {
    $name = if ($m.key) { "KakaoTalk_$($m.key)_00.jpg" } elseif ($m.after -and $Got["$RoomName$i"]) { "KakaoTalk_$($m.after)_00.jpg" } else { '' }
    [pscustomobject]@{ e = $i; name = $name; key = "$(KeyOf $name)"; n = $m.n; day = [datetime]$m.day; r = (Box 100 $y 120 120); video = [bool]$m.video; rid = "$i"; ok = $true }; $y += 130; $i++
  }
  $heads = @([pscustomobject]@{ y = 280; d = [datetime]$World.rooms.$RoomName.items[0].day }, [pscustomobject]@{ y = $y; d = [datetime]'2000-01-01' })
  @{ heads = $heads; items = @($items); sig = "$RoomName$($Got.Count)" }
}
function SaveOne($dw, $it) {
  $m = $World.rooms.$RoomName.items[$it.e]; $n = 0; [Console]::Out.WriteLine("SAVE $RoomName $($it.e)")
  foreach ($f in $m.files) {
    $b = [IO.Path]::GetFileNameWithoutExtension($f.name); $x = [IO.Path]::GetExtension($f.name); $p = Join-Path $RecvDir $f.name; $k = 0
    while (Test-Path -LiteralPath $p) { $k++; $p = Join-Path $RecvDir "$b ($k)$x" }
    [IO.File]::WriteAllBytes($p, [Convert]::FromBase64String($f.data)); $n++
  }
  if ($m.stuck) { throw '기다렸지만 나타나지 않음: 저장 결과' }
  $Got["$RoomName$($it.e)"] = 1; @{ good = $(if ($m.nofile) { [int]$m.n } else { $n }); bad = 0 }
}
[void](New-Item -ItemType Directory -Force $RecvDir)
. ([scriptblock]::Create($body))
exit $code
