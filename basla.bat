@echo off
cd /d "%~dp0"
echo 1/3 n8n ve Qdrant...
docker start self-hosted-ai-starter-kit-postgres-1 qdrant n8n
echo 2/3 Berber bazasi ve Redis...
docker compose up -d
echo 3/3 API. Bu pencereni baglama.
start "" /b cmd /c "timeout /t 8 /nobreak >nul & start http://127.0.0.1:8000 & start http://127.0.0.1:8000/admin"
call venv\Scripts\activate
uvicorn berber_api:app --port 8000
pause
