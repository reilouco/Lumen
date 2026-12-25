# Execute no Developer PowerShell x64 do Visual Studio 2022 com Windows SDK e C++/WinRT.
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$src = Join-Path $root 'src\Nativos'
$out = Join-Path $root 'build\nativos'
$compiler = (Get-Command -Name cl.exe -ErrorAction Stop).Source
if ($env:VSCMD_ARG_TGT_ARCH -ne 'x64') { throw 'Use o ambiente x64 do Visual Studio.' }
New-Item -ItemType Directory -Force -Path $out | Out-Null
$targets = @(
    @('TintaSL', 'TintaSL.dll'),
    @('AtmosferaSL', 'AtmosferaSL.dll'),
    @('PulsoSL', 'PulsoSL.exe'),
    @('SpotifySL', 'SpotifySL.exe'),
    @('Avisos', 'AvisosK580.exe')
)
Push-Location -LiteralPath $out
try {
    foreach ($pair in $targets) {
        $params = @('/nologo','/std:c++20','/EHsc','/utf-8','/O2','/MT','/permissive-')
        if ($pair[1].EndsWith('.dll')) { $params += '/LD' }
        $params += @( (Join-Path $src ($pair[0] + '.cpp')), ('/Fe:' + $pair[1]), '/link', 'ole32.lib', 'uuid.lib', 'windowsapp.lib', 'user32.lib', 'advapi32.lib', 'propsys.lib' )
        & $compiler @params
        if ($LASTEXITCODE -ne 0) { throw ('Erro em ' + $pair[0]) }
    }
    Get-ChildItem -LiteralPath $out -File | Where-Object { $_.Extension -in @('.dll','.exe') } | Select-Object Name, Length
}
finally { Pop-Location }
