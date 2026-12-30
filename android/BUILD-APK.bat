@echo off
REM ===========================================================================
REM  Build the Android app (APK) for Grocery POS.
REM
REM  It carries the latest backend and frontend from this project into the app
REM  first, so the phone always gets what the counter PC runs.
REM
REM  The finished file is copied to GroceryPOS.apk in the project folder.
REM ===========================================================================
setlocal

REM Where Java, the Android SDK and Gradle live on this machine.
REM Change this one line if yours are somewhere else.
set "TOOLS=%USERPROFILE%\android-build"
set "JAVA_HOME=%TOOLS%\jdk\jdk-17.0.21.1+2"
set "ANDROID_HOME=%TOOLS%\sdk"
set "GRADLE=%TOOLS%\gradle\gradle-8.7\bin\gradle.bat"

if not exist "%JAVA_HOME%\bin\java.exe" (
  echo.
  echo   Java was not found at %JAVA_HOME%
  echo   The Android build tools are missing. See README, "Building the APK".
  echo.
  pause
  exit /b 1
)

cd /d "%~dp0"

echo.
echo   Building the app. The first build takes a few minutes.
echo.
call "%GRADLE%" assembleRelease --no-daemon ^
  "-Dorg.gradle.internal.http.socketTimeout=180000" ^
  "-Dorg.gradle.internal.http.connectionTimeout=180000"

if errorlevel 1 (
  echo.
  echo   The build failed. The messages above say why.
  echo.
  pause
  exit /b 1
)

copy /Y "app\build\outputs\apk\release\app-release.apk" "..\GroceryPOS.apk" >nul

echo.
echo   ===================================================================
echo     Done.  The app is at:  GroceryPOS.apk
echo.
echo     Copy it to an Android phone and open it. Android will ask once
echo     for permission to install an app from outside the Play Store.
echo   ===================================================================
echo.
pause
