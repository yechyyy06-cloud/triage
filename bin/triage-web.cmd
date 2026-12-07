@echo off
rem triage workbench launcher - starts local server and opens browser
cd /d "%~dp0.."
"%~dp0..\.venv\Scripts\triage.exe" serve %*
if errorlevel 1 pause
