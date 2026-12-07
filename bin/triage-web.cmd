@echo off
rem triage workbench: start the server in the background, then open the browser.
rem The browser is launched by cmd (ShellExecute), because on this machine
rem Python cannot launch Edge directly - it exits with code 21.
cd /d "%~dp0.."

start "" "%~dp0..\.venv\Scripts\pythonw.exe" -m triage.cli serve --no-browser

rem Wait ~4s for the server to come up. ping is used instead of timeout
rem because timeout fails when stdin is redirected.
ping -n 5 127.0.0.1 >nul

set URL=http://127.0.0.1:8765/
start "" msedge.exe "%URL%" 2>nul
if errorlevel 1 start "" "%URL%"
exit
