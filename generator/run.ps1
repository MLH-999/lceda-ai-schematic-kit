param([Parameter(Mandatory=$true)][string]$js, [Parameter(Mandatory=$true)][string]$name, [int]$timeout = 300000, [string]$session = 'bbdd4ad7-ac31-4451-a89c-0594b3d8023a', [switch]$nolib)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$OutputEncoding = [Text.Encoding]::UTF8
$root = Split-Path -Parent $PSScriptRoot
$outDir = Join-Path $PSScriptRoot 'out'
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$body = Get-Content -Raw -Encoding UTF8 -LiteralPath $js
if ($nolib) { $all = $body } else {
  $lib = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $root 'eda-overlap-ext\js\index.js')
  $all = $lib + "`n" + $body
}
$runFile = Join-Path $PSScriptRoot ("_run_" + $name + ".js")
[IO.File]::WriteAllText($runFile, $all, (New-Object System.Text.UTF8Encoding($false)))
$rawOut = Join-Path $outDir ($name + ".raw.txt")
$cli = "G:\工作\JLCDFMApp-setup-x86_64-3.1.6\lceda-pro\lceda-pro.exe"
$env:ELECTRON_RUN_AS_NODE = '1'
$sw = [Diagnostics.Stopwatch]::StartNew()
$t = (& $cli invoke --session $session --timeout $timeout --code-file $runFile 2>&1 | Out-String)
$sw.Stop()
[IO.File]::WriteAllText($rawOut, $t, (New-Object System.Text.UTF8Encoding($false)))
$idx = $t.IndexOf('{"ok"')
if ($idx -lt 0) { Write-Host "NO JSON. elapsed=$($sw.Elapsed.TotalSeconds)s rawLen=$($t.Length)"; Write-Host $t.Substring(0, [Math]::Min(1200, $t.Length)); exit 2 }
$json = $t.Substring($idx)
$jsonPath = Join-Path $outDir ($name + ".json")
# strip png to keep the json light, decode to a png next to it
$m = [regex]::Match($json, '"png":"([^"]*)"')
if ($m.Success -and $m.Groups[1].Value.Length -gt 100) {
  $pngPath = Join-Path $outDir ($name + ".png")
  [IO.File]::WriteAllBytes($pngPath, [Convert]::FromBase64String($m.Groups[1].Value))
  Write-Host "PNG -> $pngPath ($((Get-Item $pngPath).Length) bytes)"
  $json = $json.Remove($m.Index, $m.Length).Insert($m.Index, '"png":"<see ' + $name + '.png>"')
}
[IO.File]::WriteAllText($jsonPath, $json, (New-Object System.Text.UTF8Encoding($false)))
$ok = $json.StartsWith('{"ok":true')
Write-Host ("elapsed={0:n1}s raw={1} bytes json={2} bytes ok={3}" -f $sw.Elapsed.TotalSeconds, $t.Length, (Get-Item $jsonPath).Length, $ok)
if (-not $ok) { Write-Host $json.Substring(0, [Math]::Min(600, $json.Length)); exit 3 }
$km = [regex]::Match($json, '"value":\{[^{]*')
if ($km.Success) { Write-Host ("value: " + $km.Value.Substring(0, [Math]::Min(400, $km.Value.Length))) }
Write-Host ("raw tail: " + $json.Substring([Math]::Max(0, $json.Length - 300)))
