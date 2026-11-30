@echo off
rem Запуск проекта «Нефтебаза» в Windows
rem AI-EDIT: DeepSeek V4.1 Flash Free | 2026-12-01
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Виртуальное окружение не найдено. Создаю...
    python -m venv .venv
    .venv\Scripts\python.exe -m pip install -r requirements.txt
)

if not exist "db.sqlite3" (
    echo Первичная настройка базы данных...
    .venv\Scripts\python.exe manage.py migrate
    .venv\Scripts\python.exe manage.py seed_demo
)

echo.
echo   Нефтебаза: http://127.0.0.1:8000/
echo   Админка:   http://127.0.0.1:8000/admin/  (admin / admin12345)
echo.
.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
