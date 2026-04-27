@echo off
setlocal

set "ROOT=%~dp0"
set "LOCAL_EXE=%ROOT%mcp-manager.exe"
set "DIST_EXE=%ROOT%dist\mcp-manager.exe"
set "LOCAL_CLI=%ROOT%mcp-manager-cli.exe"
set "DIST_CLI=%ROOT%dist\mcp-manager-cli.exe"

if exist "%LOCAL_EXE%" (
  set "APP=%LOCAL_EXE%"
  goto run_exe
)

if exist "%DIST_EXE%" (
  set "APP=%DIST_EXE%"
  goto run_exe
)

where python >nul 2>nul
if errorlevel 1 (
  echo Could not find mcp-manager.exe or Python.
  echo Download the Release exe, or install Python 3.11+ to run from source.
  pause
  exit /b 1
)

pushd "%ROOT%" >nul
if "%~1"=="" (
  python -m mcp_installer
) else (
  python -m mcp_installer %*
)
set "EXIT_CODE=%ERRORLEVEL%"
popd >nul
goto end

:run_exe
if "%~1"=="" (
  "%APP%"
) else (
  if exist "%LOCAL_CLI%" (
    "%LOCAL_CLI%" %*
  ) else if exist "%DIST_CLI%" (
    "%DIST_CLI%" %*
  ) else (
    "%APP%" %*
  )
)
set "EXIT_CODE=%ERRORLEVEL%"

:end
if not "%EXIT_CODE%"=="0" (
  echo.
  echo mcp-manager exited with code %EXIT_CODE%.
)
echo.
pause
exit /b %EXIT_CODE%
