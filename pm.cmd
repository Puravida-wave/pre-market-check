@echo off
rem pm: short commands for the pre-market agent. Run "pm" on its own to see them.
rem Each one prints the real command before it runs it. Details: docs\short-commands.md
setlocal
pushd "%~dp0"
python -m premarket.cli.shortcuts %*
set PM_EXIT=%ERRORLEVEL%
popd
endlocal & exit /b %PM_EXIT%
