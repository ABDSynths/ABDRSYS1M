@echo off
setlocal
python "%~dp0run_system1m_campaign.py" %*
exit /b %ERRORLEVEL%
