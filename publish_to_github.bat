@echo off
setlocal
cd /d "%~dp0"
where git >nul 2>&1 || (echo Install Git for Windows first. & exit /b 1)
echo Create a NEW EMPTY repository named Enose-Digital-Twin-Pro on Devil-506 first.
echo No README, license or gitignore initialization is needed for this script.
set /p GO=Type YES to push this source to Devil-506/Enose-Digital-Twin-Pro: 
if /I not "%GO%"=="YES" exit /b 0
if exist .git (echo Git repository already exists. Use git status and inspect remotes first. & exit /b 1)
git init -b main || exit /b 1
git add . || exit /b 1
git commit -m "E-Nose v10: separated web, API, ML and CI" || exit /b 1
git remote add origin https://github.com/Devil-506/Enose-Digital-Twin-Pro.git || exit /b 1
git push -u origin main || (echo Push failed. Check repository existence, GitHub sign-in, and remote history. Do not force push. & exit /b 1)
echo Published. Check the GitHub Actions tab.
