@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
set "SRC=%~dp0"
set "NAME=congcong-guide"
set "DONE=0"

for %%B in ("%USERPROFILE%\.workbuddy\skills" "%USERPROFILE%\.codebuddy\skills" "%USERPROFILE%\.agents\skills" "%USERPROFILE%\.claude\skills" "%USERPROFILE%\.codex\skills") do (
  if exist "%%~B" (
    if exist "%%~B\%NAME%" rmdir /s /q "%%~B\%NAME%"
    xcopy "%SRC%" "%%~B\%NAME%\" /e /i /q /y >nul
    if exist "%%~B\%NAME%\.git" rmdir /s /q "%%~B\%NAME%\.git"
    echo 已安装到 %%~B\%NAME%
    set "DONE=1"
  )
)

if "%DONE%"=="0" (
  if exist "%USERPROFILE%\.workbuddy" (
    set "BASE=%USERPROFILE%\.workbuddy\skills"
  ) else if exist "%USERPROFILE%\.codebuddy" (
    set "BASE=%USERPROFILE%\.codebuddy\skills"
  ) else (
    set "BASE=%USERPROFILE%\.workbuddy\skills"
  )
  if not exist "!BASE!" mkdir "!BASE!"
  xcopy "%SRC%" "!BASE!\%NAME%\" /e /i /q /y >nul
  echo 没找到已有的 Skill 目录，已装到 !BASE!\%NAME%
)

echo.
echo 装好了。用 WorkBuddy 打开一个本地文件夹，直接说：孩子二上人教新版数学，六的乘法口诀老错，帮我找这一课。
if /i not "%~1"=="--no-pause" pause
