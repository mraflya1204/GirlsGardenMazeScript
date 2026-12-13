@echo off
rem Builds the Windows version into dist\RAMI (and dist\RAMI-<version>.zip).
rem   windows\build.bat           -> dist\RAMI-dev.zip
rem   windows\build.bat v1.1.0    -> dist\RAMI-v1.1.0.zip   (the release workflow passes the tag)
rem Needs: Python 3.12 (python.org, "Add to PATH"), and Tesseract OCR installed
rem (https://github.com/UB-Mannheim/tesseract/wiki) so it can be bundled.
cd /d "%~dp0.."
set "VER=%~1"
if "%VER%"=="" set "VER=dev"
if not exist build\venv python -m venv build\venv || goto :error
call build\venv\Scripts\activate.bat || goto :error
python -m pip install --upgrade pip >nul
python -m pip install -r windows\requirements.txt || goto :error
pyinstaller --noconfirm --distpath dist --workpath build\pyinstaller windows\rami.spec || goto :error
if exist "%ProgramFiles%\Tesseract-OCR\tesseract.exe" (
    xcopy /e /i /q /y "%ProgramFiles%\Tesseract-OCR" dist\RAMI\tesseract >nul
) else (
    echo WARNING: Tesseract not found in "%ProgramFiles%\Tesseract-OCR" - not bundled.
)
copy /y windows\stop.bat dist\RAMI\ >nul
copy /y windows\README.txt dist\RAMI\ >nul
powershell -NoProfile -Command "Compress-Archive -Force -Path dist\RAMI -DestinationPath dist\RAMI-%VER%.zip"
echo.
echo Done: dist\RAMI\RAMI.exe  (zip: dist\RAMI-%VER%.zip)
exit /b 0
:error
echo Build failed.
exit /b 1
