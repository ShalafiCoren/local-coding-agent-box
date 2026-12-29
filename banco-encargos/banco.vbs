' Lanza el banco sin ventana, para una tarea programada: un trabajo largo no debe depender de una consola abierta.
' Usa el python del PATH. Los argumentos pasan tal cual a banco.py.
Set s = CreateObject("WScript.Shell"): a = "": For Each x In WScript.Arguments: a = a & " """ & x & """": Next
d = CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName)
s.Run "python -P """ & d & "\banco.py""" & a, 0, True
