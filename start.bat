@echo off
setlocal
node "%~dp0scripts\run.mjs" %*
exit /b %ERRORLEVEL%
