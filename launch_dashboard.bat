@echo off
cd /d C:\Users\admin\shorts-pipeline
echo Shorts Dashboard 시작 중...
start "" /B cmd /c "timeout /t 5 /nobreak > nul && start http://localhost:8501"
"C:\Users\admin\AppData\Local\Python\pythoncore-3.14-64\python.exe" -m streamlit run dashboard.py --server.headless true
