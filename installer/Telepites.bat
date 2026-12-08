@echo off
REM IdeaForge telepitese: a program mappajat bemasolja a felhasznaloi Programs
REM mappaba, es parancsikont tesz a Start menube es az Asztalra.
REM A regi 3D Muhely programot es parancsikonjait eltavolitja.
REM A beallitasok (%APPDATA%\3D_Muhely) es a fo mappa (Drive) megmaradnak.
cd /d "%~dp0"
set "SRC=%~dp0"
set "DEST=%LOCALAPPDATA%\Programs\IdeaForge"

if not exist "%SRC%IdeaForge.exe" goto :nofile

echo IdeaForge telepitese ide: %DEST%
taskkill /im IdeaForge.exe /f >nul 2>nul
taskkill /im 3D_Muhely.exe /f >nul 2>nul
timeout /t 1 /nobreak >nul
robocopy "%SRC%." "%DEST%" /MIR /XF Telepites.bat OLVASSEL.txt /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 goto :err

powershell -NoProfile -ExecutionPolicy Bypass -Command "$t=Join-Path $env:LOCALAPPDATA 'Programs\IdeaForge\IdeaForge.exe'; $w=New-Object -ComObject WScript.Shell; $regi='3D M'+[char]0x171+'hely.lnk'; foreach($d in @([Environment]::GetFolderPath('Programs'),[Environment]::GetFolderPath('Desktop'))){ Remove-Item -LiteralPath (Join-Path $d $regi) -ErrorAction SilentlyContinue; $l=$w.CreateShortcut((Join-Path $d 'IdeaForge.lnk')); $l.TargetPath=$t; $l.WorkingDirectory=(Split-Path $t); $l.IconLocation=$t; $l.Description='Otlet- es projektrendezo'; $l.Save() }; $old=Join-Path $env:LOCALAPPDATA 'Programs\3D_Muhely'; if(Test-Path $old){ Remove-Item -LiteralPath $old -Recurse -Force -ErrorAction SilentlyContinue }"
if errorlevel 1 goto :err

echo.
echo ==========================================================
echo  KESZ! Inditas: Start menu vagy Asztal - IdeaForge ikon
echo  (A kicsomagolt mappa most mar torolheto.)
echo ==========================================================
start "" "%DEST%\IdeaForge.exe"
goto :end

:nofile
echo HIBA: a Telepites.bat-ot a kicsomagolt IdeaForge mappabol inditsd
echo (ugyanott, ahol az IdeaForge.exe van), ne a zip-en belulrol.
goto :end
:err
echo *** HIBA tortent a telepites kozben. ***
:end
echo.
pause
