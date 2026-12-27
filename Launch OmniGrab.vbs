Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")
appDir = fso.GetParentFolderName(WScript.ScriptFullName)
shell.CurrentDirectory = appDir

exePath = appDir & "\dist\OmniGrab.exe"
If fso.FileExists(exePath) Then
    shell.Run """" & exePath & """", 1, False
    WScript.Quit
End If

pywPath = "C:\Users\Ritesh\AppData\Local\Python\pythoncore-3.14-64\pythonw.exe"
If Not fso.FileExists(pywPath) Then
    pywPath = "pythonw.exe"
End If

shell.Run """" & pywPath & """ """ & appDir & "\main.py""", 0, False
