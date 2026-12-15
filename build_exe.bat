@echo off
chcp 65001 >nul
rem 一键打包 Windows .exe（在本机 Windows 上双击运行即可）
rem 产物：dist\AIBotGroupChat.exe，双击启动并自动打开浏览器
python -m pip install --upgrade pyinstaller || goto :err
python -m PyInstaller --noconfirm --onefile --console ^
  --name AIBotGroupChat ^
  --add-data "static;static" ^
  main.py || goto :err
echo.
echo ✅ 打包完成：dist\AIBotGroupChat.exe
pause
exit /b 0
:err
echo ❌ 打包失败，请确认已安装 Python 3.9+ 并勾选 Add to PATH
pause
exit /b 1
