@echo off
rem Builds the Windows version into dist\RAMI (and dist\RAMI-<version>.zip):
rem   RAMI.exe       the window (the Tauri app in app\)
rem   rami-bot.exe   the bot, with _internal\ (PyInstaller)
rem   tesseract\     Tesseract OCR, if it is installed here
rem   windows\build.bat           -> dist\RAMI-dev.zip
rem   windows\build.bat v1.2.0    -> dist\RAMI-v1.2.0.zip   (the release workflow passes the tag)
rem Needs: Python 3.12 (python.org, "Add to PATH"), Node.js 22 or newer, Rust (rustup.rs),
rem and Tesseract OCR (https://github.com/UB-Mannheim/tesseract/wiki) so it can be bundled.
cd /d "%~dp0.."
set "VER=%~1"
if "%VER%"=="" set "VER=dev"
if exist dist\RAMI rmdir /s /q dist\RAMI
if not exist build\venv python -m venv build\venv || goto :error
call build\venv\Scripts\activate.bat || goto :error
python -m pip install --upgrade pip >nul
python -m pip install -r windows\requirements.txt || goto :error
pyinstaller --noconfirm --distpath dist --workpath build\pyinstaller windows\rami.spec || goto :error
rem the window; RAMI_VERSION is the version it shows and updates from
set "RAMI_VERSION=%VER%"
pushd app
call npm ci || (popd & goto :error)
call npx tauri build --no-bundle || (popd & goto :error)
popd
copy /y app\src-tauri\target\release\rami.exe dist\RAMI\RAMI.exe >nul || goto :error
if exist "%ProgramFiles%\Tesseract-OCR\tesseract.exe" (
    xcopy /e /i /q /y "%ProgramFiles%\Tesseract-OCR" dist\RAMI\tesseract >nul
) else (
    echo WARNING: Tesseract not found in "%ProgramFiles%\Tesseract-OCR" - not bundled.
)
copy /y windows\stop.bat dist\RAMI\ >nul
copy /y windows\README.txt dist\RAMI\ >nul
copy /y LICENSE dist\RAMI\LICENSE.txt >nul
copy /y DISCLAIMER.md dist\RAMI\ >nul
copy /y THIRD_PARTY_NOTICES.md dist\RAMI\ >nul
powershell -NoProfile -Command "Compress-Archive -Force -Path dist\RAMI -DestinationPath dist\RAMI-%VER%.zip"
echo.
echo Done: dist\RAMI\RAMI.exe  (zip: dist\RAMI-%VER%.zip)
exit /b 0
:error
echo Build failed.
exit /b 1
