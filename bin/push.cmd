@echo off
rem Push to GitHub. Git ignores the Windows system proxy, so a running VPN
rem does not help git unless the proxy is passed explicitly. Try the local
rem proxy first, then fall back to a direct connection.
rem Keep this file ASCII-only: cmd reads it as GBK and non-ASCII breaks parsing.
cd /d "%~dp0.."

echo [1/2] trying local proxy 127.0.0.1:7890 ...
git -c http.proxy=http://127.0.0.1:7890 -c https.proxy=http://127.0.0.1:7890 push origin %*
if not errorlevel 1 goto done

echo.
echo [2/2] proxy failed, trying direct ...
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
