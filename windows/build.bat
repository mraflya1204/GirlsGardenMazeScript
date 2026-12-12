@echo off
rem Builds the Windows version into dist\MLGG (and dist\MLGG-windows.zip).
rem Needs: Python 3.12 (python.org, "Add to PATH"), and Tesseract OCR installed
rem (https://github.com/UB-Mannheim/tesseract/wiki) so it can be bundled.
cd /d "%~dp0.."
if not exist build\venv python -m venv build\venv || goto :error
call build\venv\Scripts\activate.bat || goto :error
python -m pip install --upgrade pip >nul
python -m pip install -r windows\requirements.txt || goto :error
pyinstaller --noconfirm --distpath dist --workpath build\pyinstaller windows\mlgg.spec || goto :error
if exist "%ProgramFiles%\Tesseract-OCR\tesseract.exe" (
    xcopy /e /i /q /y "%ProgramFiles%\Tesseract-OCR" dist\MLGG\tesseract >nul
) else (
    echo WARNING: Tesseract not found in "%ProgramFiles%\Tesseract-OCR" - not bundled.
)
copy /y windows\stop.bat dist\MLGG\ >nul
copy /y windows\README.txt dist\MLGG\ >nul
powershell -NoProfile -Command "Compress-Archive -Force -Path dist\MLGG -DestinationPath dist\MLGG-windows.zip"
echo.
echo Done: dist\MLGG\MLGG.exe  (zip: dist\MLGG-windows.zip)
exit /b 0
:error
echo Build failed.
exit /b 1
