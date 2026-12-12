@echo off
echo Starting Redis, Celery worker (--pool=solo), and Django dev server...
start "DES Redis" cmd /k ""C:\Users\RUNAL BHOSALE\AppData\Local\Programs\Redis\redis-server.exe" "C:\Users\RUNAL BHOSALE\AppData\Local\Programs\Redis\redis.windows.conf""
timeout /t 2 /nobreak >nul
start "DES Celery Worker" cmd /k ""C:\DES Soln 2.0\.venv\Scripts\celery.exe" -A DESSoln worker --pool=solo -l info"
"C:\DES Soln 2.0\.venv\Scripts\python.exe" manage.py runserver
