# KâğıtKöprü AI sunucusunu telefondan erişilebilir şekilde başlatır (sahibi: Ahmet).
#   .\start.ps1
# --timeout-keep-alive 75: iPhone kamerası açıkken bekleyen bağlantı sunucu tarafından
# 5 sn'de kapatılmasın (Safari fotoğraf yüklemesini bu bağlantıdan göndermeye çalışıyor).
Set-Location $PSScriptRoot
$ip = (Get-NetIPAddress -AddressFamily IPv4 -InterfaceAlias "Wi-Fi" -ErrorAction SilentlyContinue | Select-Object -First 1).IPAddress
if ($ip) { Write-Host "Telefondan: http://${ip}:8000   (PIN dizüstü ekranının sağ üstünde)" -ForegroundColor Green }
Write-Host "Dizüstünde: http://localhost:8000" -ForegroundColor Green
.\.venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8000 --timeout-keep-alive 75
