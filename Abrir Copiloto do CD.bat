@echo off
REM Abre o Copiloto do CD pronto para apresentar (numeros do exemplo das 08:00).
cd /d "%~dp0"
start "" cmd /c "timeout /t 6 /nobreak >nul & start http://localhost:8502/?hora=08:00"
python -m streamlit run app.py --server.port 8502 --server.headless true
