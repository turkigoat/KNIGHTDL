Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")
scriptsDir = fso.GetParentFolderName(WScript.ScriptFullName)
appDir = fso.GetParentFolderName(scriptsDir)
pythonw = appDir & "\.venv\Scripts\pythonw.exe"
launcher = appDir & "\launcher.py"

If fso.FileExists(pythonw) Then
    shell.CurrentDirectory = appDir
    shell.Run Chr(34) & pythonw & Chr(34) & " " & Chr(34) & launcher & Chr(34), 0, False
Else
    shell.CurrentDirectory = appDir
    shell.Run "cmd /c start.bat", 1, False
End If
