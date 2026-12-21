$ErrorActionPreference="Stop"
Set-Location (Split-Path $PSScriptRoot)
$py=(Get-Command python.exe -ErrorAction Stop).Source
& $py -c "import sys; assert sys.version_info[:2]==(3,12) and sys.prefix==sys.base_prefix, 'Use the base Python 3.12 interpreter for packaging'"
if($LASTEXITCODE){throw "Unsupported build interpreter"}
$compiler="$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if(!(Test-Path .build/webview/lib/net462/Microsoft.Web.WebView2.Core.dll)){
    New-Item -ItemType Directory -Path .build -Force | Out-Null
    Invoke-WebRequest 'https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/1.0.2903.40/microsoft.web.webview2.1.0.2903.40.nupkg' -OutFile .build/webview.zip
    Expand-Archive .build/webview.zip .build/webview -Force
}
& $py -B windows/package.py
if($LASTEXITCODE){throw "Staging failed"}
& $compiler /nologo /target:winexe /optimize+ /platform:x64 /win32icon:assets\niko.ico /out:release\2.0.0\NIKO\NIKO.exe /reference:release\2.0.0\NIKO\Microsoft.Web.WebView2.Core.dll /reference:release\2.0.0\NIKO\Microsoft.Web.WebView2.WinForms.dll windows\Niko.cs
if($LASTEXITCODE){throw "Application build failed"}


& $py -B windows/package.py --zip
if($LASTEXITCODE){throw "Archive failed"}
$hash=(Get-Content release/2.0.0/NIKO-2.0.0-win-x64.sha256).Split(" ")[0]
(Get-Content windows/Setup.cs -Raw).Replace('HASH_VALUE',$hash) | Set-Content .build/Setup.cs
& $compiler /nologo /target:winexe /optimize+ /platform:x64 /win32icon:assets\niko.ico /out:release\2.0.0\NIKO-Setup-2.0.exe /reference:System.IO.Compression.dll /reference:System.IO.Compression.FileSystem.dll .build\Setup.cs
if($LASTEXITCODE){throw "Setup build failed"}
