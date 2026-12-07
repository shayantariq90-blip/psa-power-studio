@echo off
setlocal
set "PY_EXE=C:\Users\dell\AppData\Local\Python\pythoncore-3.14-64\python.exe"
if exist "%PY_EXE%" (
    "%PY_EXE%" "%~dp0main.py" %*
) else (
    python "%~dp0main.py" %*
)
