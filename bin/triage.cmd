@echo off
rem triage launcher - lets "triage" work from any directory
rem %~dp0 = folder of this file, so moving the project breaks nothing
"%~dp0..\.venv\Scripts\triage.exe" %*
