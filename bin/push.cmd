@echo off
rem Push to GitHub, trying the local proxy first then falling back to direct.
rem Git does not read the Windows system proxy, so a running VPN does not help
rem git unless the proxy is passed explicitly.
cd /d "%~dp0.."

echo [1/2] 尝试通过本地代理推送...
git -c http.proxy=http://127.0.0.1:7890 -c https.proxy=http://127.0.0.1:7890 push origin %*
if not errorlevel 1 goto done

echo.
echo [2/2] 代理不可用，改走直连...
git push origin %*
if errorlevel 1 (
  echo.
  echo 推送失败。请检查网络，或确认梯子是否开着。
  pause
  exit /b 1
)

:done
echo.
echo 推送完成。
ping -n 4 127.0.0.1 >nul
