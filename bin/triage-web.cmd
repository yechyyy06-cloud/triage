@echo off
rem triage workbench launcher.
rem Starts the server in the background only if it is not already running,
rem then opens the browser. The browser is opened by cmd (ShellExecute),
rem because on this machine Python cannot launch Edge directly (exit code 21).
rem Keep this file ASCII-only: cmd reads it as GBK.
cd /d "%~dp0.."

set URL=http://127.0.0.1:8765/

rem Already serving? Then just open the page instead of starting a second server.
curl -s -o nul --max-time 2 %URL%
if not errorlevel 1 goto open

start "" "%~dp0..\.venv\Scripts\pythonw.exe" -m triage.cli serve --no-browser
ping -n 5 127.0.0.1 >nul

:open
start "" msedge.exe "%URL%" 2>nul
if errorlevel 1 start "" "%URL%"
exit
