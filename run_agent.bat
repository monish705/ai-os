@echo off
REM Add Tesseract to PATH for this session
set "PATH=%PATH%;C:\Program Files\Tesseract-OCR"

REM Check if any arguments were provided
if "%~1"=="" (
    REM No arguments, run in interactive mode (script will ask for input)
    python main_agent.py
) else (
    REM Pass all arguments to the python script
    python main_agent.py %*
)

REM Pause so the window doesn't close immediately if there's an error
pause
