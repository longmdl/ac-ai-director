@echo off
rem One launcher for everything:  acd setup | doctor | new | run | session | review     (in PowerShell: .\acd doctor)
rem It uses the checkout's own Python environment (.venv), which "acd setup" creates.
setlocal
set "H=%~dp0"
set "PY=%H%.venv\Scripts\python.exe"
if exist "%PY%" goto go
if /i not "%~1"=="setup" if /i not "%~1"=="doctor" (
  echo Not set up yet. Run:  acd setup
  exit /b 1
)
where python >nul 2>nul
if errorlevel 1 (
  echo Python is missing. Install Python 3.10 or newer from python.org, tick "Add python.exe to PATH", open a new terminal and try again.
  exit /b 1
)
if /i "%~1"=="doctor" (
  set "PY=python"
  goto go
)
echo Creating the Python environment in .venv ...
python -m venv "%H%.venv"
if errorlevel 1 exit /b 1
:go
set "T="
if /i "%~1"=="setup" set "T=setup.py"
if /i "%~1"=="doctor" set "T=doctor.py"
if /i "%~1"=="new" set "T=new_project.py"
if /i "%~1"=="run" set "T=run_pipeline.py"
if /i "%~1"=="session" set "T=session.py"
if /i "%~1"=="review" set "T=shot_review.py"
if not defined T (
  echo Usage: acd setup ^| doctor ^| new ^| run ^| session ^| review   ^(add -h for help, e.g. acd new -h^)
  exit /b 1
)
set "ARGS="
:more
shift
if "%~1"=="" goto call
set ARGS=%ARGS% %1
goto more
:call
"%PY%" "%H%pipeline\tools\%T%" %ARGS%
exit /b %errorlevel%
