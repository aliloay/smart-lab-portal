# Builds the top cover of the reusable-bin dock (run gen_cover.py first). Uses the door and environment helpers;
# CoverParts.cs is compiled instead of DockParts.cs. Usage: build.ps1 [all|cover|refs|assembly]
param([string]$Which = "all", [string]$Out = "out")
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$redist = "C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\api\redist"
$asm = "$redist\SolidWorks.Interop.sldworks.dll", "$redist\SolidWorks.Interop.swconst.dll"
foreach ($a in $asm) { Add-Type -Path $a }
Add-Type -Path (Join-Path $here "..\door_enclosure\Build.cs"), (Join-Path $here "..\env_enclosure\EnvParts.cs"), (Join-Path $here "CoverParts.cs") -ReferencedAssemblies ($asm + "System.Core")
$out = Join-Path $here $Out
New-Item -ItemType Directory -Force $out | Out-Null
$t = Get-Date
$log = [Builder]::Run((Join-Path $here "params.json"), $out, $Which)
$log
Add-Type -AssemblyName System.Drawing
Get-ChildItem $out -Filter *.bmp | ForEach-Object {
  $img = [System.Drawing.Image]::FromFile($_.FullName)
  $img.Save(($_.FullName -replace '\.bmp$', '.png'), [System.Drawing.Imaging.ImageFormat]::Png); $img.Dispose()
  Remove-Item $_.FullName
}
"done in {0:0} s -> {1}" -f ((Get-Date) - $t).TotalSeconds, $out
