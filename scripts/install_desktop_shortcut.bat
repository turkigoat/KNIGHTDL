@echo off
title Install KNIGHTDL Desktop Shortcut
cd /d "%~dp0\.."

set "APP_DIR=%CD%\"
set "TARGET=%APP_DIR%scripts\KNIGHTDL_Silent.vbs"
set "ICON_PATH=%APP_DIR%static\knightdl.ico"
set "SHORTCUT=%USERPROFILE%\Desktop\KNIGHTDL.lnk"

echo Generating custom KNIGHTDL icon and updating Desktop shortcut...

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "Add-Type -AssemblyName System.Drawing; " ^
  "$size = 256; " ^
  "$bmp = New-Object System.Drawing.Bitmap($size, $size); " ^
  "$g = [System.Drawing.Graphics]::FromImage($bmp); " ^
  "$g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias; " ^
  "$g.Clear([System.Drawing.Color]::Transparent); " ^
  "$rect = New-Object System.Drawing.Rectangle(12, 12, 232, 232); " ^
  "$r = 56; " ^
  "$path = New-Object System.Drawing.Drawing2D.GraphicsPath; " ^
  "$path.AddArc($rect.X, $rect.Y, $r, $r, 180, 90); " ^
  "$path.AddArc($rect.Right - $r, $rect.Y, $r, $r, 270, 90); " ^
  "$path.AddArc($rect.Right - $r, $rect.Bottom - $r, $r, $r, 0, 90); " ^
  "$path.AddArc($rect.X, $rect.Bottom - $r, $r, $r, 90, 90); " ^
  "$path.CloseFigure(); " ^
  "$brush = New-Object System.Drawing.Drawing2D.LinearGradientBrush($rect, [System.Drawing.Color]::FromArgb(255, 99, 102, 241), [System.Drawing.Color]::FromArgb(255, 139, 92, 246), 45.0); " ^
  "$g.FillPath($brush, $path); " ^
  "$pen = New-Object System.Drawing.Pen([System.Drawing.Color]::White, 22); " ^
  "$pen.StartCap = [System.Drawing.Drawing2D.LineCap]::Round; " ^
  "$pen.EndCap = [System.Drawing.Drawing2D.LineCap]::Round; " ^
  "$pen.LineJoin = [System.Drawing.Drawing2D.LineJoin]::Round; " ^
  "$g.DrawLine($pen, 128, 66, 128, 154); " ^
  "$g.DrawLine($pen, 90, 118, 128, 156); " ^
  "$g.DrawLine($pen, 166, 118, 128, 156); " ^
  "$g.DrawLine($pen, 76, 188, 180, 188); " ^
  "$ms = New-Object System.IO.MemoryStream; " ^
  "$bmp.Save($ms, [System.Drawing.Imaging.ImageFormat]::Png); " ^
  "$pngBytes = $ms.ToArray(); " ^
  "$fs = [System.IO.File]::Create('%ICON_PATH%'); " ^
  "$bw = New-Object System.IO.BinaryWriter($fs); " ^
  "$bw.Write([uint16]0); $bw.Write([uint16]1); $bw.Write([uint16]1); " ^
  "$bw.Write([byte]0); $bw.Write([byte]0); $bw.Write([byte]0); $bw.Write([byte]0); " ^
  "$bw.Write([uint16]1); $bw.Write([uint16]32); " ^
  "$bw.Write([uint32]$pngBytes.Length); $bw.Write([uint32]22); " ^
  "$bw.Write($pngBytes); " ^
  "$bw.Close(); $fs.Close(); $g.Dispose(); $bmp.Dispose(); " ^
  "$ws = New-Object -ComObject WScript.Shell; " ^
  "$sc = $ws.CreateShortcut('%SHORTCUT%'); " ^
  "$sc.TargetPath = 'wscript.exe'; " ^
  "$sc.Arguments = '\"%TARGET%\"'; " ^
  "$sc.WorkingDirectory = '%APP_DIR%'; " ^
  "$sc.IconLocation = '%ICON_PATH%,0'; " ^
  "$sc.Description = 'KNIGHTDL - Local Video & Audio Downloader'; " ^
  "$sc.Save()"

echo.
echo [OK] Custom KNIGHTDL icon created and Desktop shortcut updated!
pause
