@echo off
rem Builds Hypermouse.exe with the C# compiler that comes with Windows (.NET Framework 4.x). No downloads needed.
cd /d "%~dp0"
set F=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319
"%F%\csc.exe" /nologo /target:winexe /optimize+ /platform:x64 /codepage:65001 /win32icon:hypermouse.ico /win32manifest:app.manifest /out:Hypermouse.exe /r:System.Windows.Forms.dll /r:System.Drawing.dll /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll Core.cs Engine.cs Ui.cs Strings.cs
