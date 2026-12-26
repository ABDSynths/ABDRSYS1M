@echo off
setlocal
python "%~dp0capture_system1m_presets.py" %*
exit /b %ERRORLEVEL%
