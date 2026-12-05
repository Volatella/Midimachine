@echo off
cd /d "%~dp0"
where pythonw >nul 2>nul && (start "" pythonw -m midimachine.gui) || (start "" py -m midimachine.gui)
