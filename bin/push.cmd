@echo off
rem Push to GitHub. Git does not read the Windows system proxy, so a running
rem VPN does not help git unless the proxy is passed explicitly.
rem The proxy port changes when the VPN client switches modes, so read it from
rem the registry instead of hardcoding.
rem Keep this file ASCII-only: cmd reads it as GBK.
cd /d "%~dp0.."

set PROXY=
for /f "tokens=2,*" %%a in ('reg query "HKCU\Software\Microsoft\Windows\CurrentVersion\Internet Settings" /v ProxyServer 2^>nul ^| findstr /i "ProxyServer"') do set PROXY=%%b

if defined PROXY (
  echo [1/2] trying system proxy %PROXY% ...
  git -c http.proxy=http://%PROXY% -c https.proxy=http://%PROXY% push origin %*
  if not errorlevel 1 goto done
  echo.
)

echo [2/2] trying direct ...
git push origin %*
if errorlevel 1 (
  echo.
  echo Push failed. Check your network or VPN.
  pause
  exit /b 1
)

:done
echo.
echo Done.
ping -n 4 127.0.0.1 >nul
