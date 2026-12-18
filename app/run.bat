@echo off
cd /d "E:\سلسة المودة"
echo Starting Al-Mawadda server at http://127.0.0.1:8000
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
pause
