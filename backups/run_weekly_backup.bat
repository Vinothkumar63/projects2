@echo off
:: Navigate to the directory containing manage.py
cd /d "C:\Users\vinot\Downloads\projects (1)\projects\savvy"

:: Run the backup command for the last 7 days
python manage.py backup_estimations --period weekly
