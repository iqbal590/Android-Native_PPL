@echo off
echo Menghubungkan ke GitHub...
git init
git remote remove origin >nul 2>&1
git remote add origin https://github.com/iqbal590/Android-Native_PPL.git
git add .
git commit -m "Update project - Smart Vehicle Security Native"
git branch -M main
echo.
echo Sedang mengunggah... Jika muncul jendela login, silakan pilih 'Sign in with your browser'
git push -u origin main
echo.
echo Selesai! Silakan cek https://github.com/iqbal590/Android-Native_PPL
pause