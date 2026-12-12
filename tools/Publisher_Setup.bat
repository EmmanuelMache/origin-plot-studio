@echo off
rem Publisher setup for Origin Plot Studio (once, owner only). Opens a window with two steps.
cd /d "%~dp0"
where pyw >nul 2>nul && (start "" pyw -3 "%~dp0publisher_setup.py" & exit /b)
where pythonw >nul 2>nul && (start "" pythonw "%~dp0publisher_setup.py" & exit /b)
echo Python was not found. Run origin_plot_app\Setup.bat first.
pause
