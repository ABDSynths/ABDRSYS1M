@echo off
setlocal
cd /d "%~dp0"
set "PORT=5370"
npx vite --port %PORT% --strictPort
