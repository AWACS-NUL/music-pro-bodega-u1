param(
    [switch]$Hotspot,
    [string]$UsuarioPartner = "bodega_musicpro",
    [string]$ClavePartner = "MusicPro2026!"
)

$ErrorActionPreference = "Stop"
$BackendDir = "C:\Proyectos-Backend"
$FrontendDir = "$BackendDir\frontend"
$BeatPayDir = "C:\Proyectos-Companero\Beatpay-Virtual"

# 1. Asegurar Node.js en el PATH de la sesiÃ³n
$nodeDir = @("C:\Program Files\nodejs", "$env:LOCALAPPDATA\Programs\nodejs") |
    Where-Object { Test-Path "$_\npm.cmd" } | Select-Object -First 1
if ($nodeDir -and ($env:Path -notlike "*$nodeDir*")) {
    $env:Path = "$nodeDir;$env:Path"
}

if (-not $Hotspot) {
    Write-Host "=== MODO LOCAL: MusicPro (:8000) <-> BeatPay Virtual (:8001) ===" -ForegroundColor Cyan

    # Asegurar datos semilla en BeatPay Virtual antes de arrancar
    & "$BeatPayDir\venv\Scripts\python.exe" "$BeatPayDir\manage.py" seed_integracion | Out-Null

    # Lanzar BeatPay Virtual en puerto 8001
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$BeatPayDir'; .\venv\Scripts\Activate.ps1; python manage.py runserver 127.0.0.1:8001"

    # Lanzar MusicPro Bodega en puerto 8000
    $cmdMusicPro = "cd '$BackendDir'; .\venv\Scripts\Activate.ps1; `$env:PARTNER_API_URL='http://127.0.0.1:8001'; `$env:PARTNER_API_USER='$UsuarioPartner'; `$env:PARTNER_API_PASSWORD='$ClavePartner'; python manage.py runserver 127.0.0.1:8000"
    Start-Process powershell -ArgumentList "-NoExit", "-Command", $cmdMusicPro

    # Lanzar Frontend React (Vite)
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$FrontendDir'; npm run dev"

    # Esperar disponibilidad de ambos puertos y capturar evidencia --en-vivo en Excel
    Write-Host "Esperando respuesta de puertos 8000 y 8001 para sincronizar Excel..." -ForegroundColor Yellow
    for ($i = 0; $i -lt 15; $i++) {
        $p8000 = Test-NetConnection -ComputerName 127.0.0.1 -Port 8000 -WarningAction SilentlyContinue
        $p8001 = Test-NetConnection -ComputerName 127.0.0.1 -Port 8001 -WarningAction SilentlyContinue
        if ($p8000.TcpTestSucceeded -and $p8001.TcpTestSucceeded) { break }
        Start-Sleep -Seconds 1
    }

    $env:PARTNER_API_URL = "http://127.0.0.1:8001"
    $env:PARTNER_API_USER = $UsuarioPartner
    $env:PARTNER_API_PASSWORD = $ClavePartner
    & "$BackendDir\venv\Scripts\python.exe" "$BackendDir\docs\generar_documentacion.py" --en-vivo

    Write-Host "Sistema completo operativo. Abre http://localhost:5173/#/integracion" -ForegroundColor Green
}
else {
    Write-Host "=== MODO HOTSPOT / RED LOCAL (2 COMPUTADORES) ===" -ForegroundColor Cyan
    $miIp = (Get-NetIPAddress -AddressFamily IPv4 | Where-Object {
        $_.IPAddress -match '^(192\.168\.|10\.|172\.(1[6-9]|2[0-9]|3[0-1])\.)' -and $_.InterfaceAlias -notmatch 'vEthernet|WSL|Loopback'
    } | Select-Object -First 1).IPAddress

    Write-Host "IPv4 detectada en este equipo: $miIp" -ForegroundColor Green
    $ipCompanero = Read-Host "Ingresa la IPv4 del equipo de tu compaÃ±ero (BeatPay)"

    # Permitir trÃ¡fico entrante al puerto 8000 si se ejecuta como Administrador
    try {
        New-NetFirewallRule -DisplayName "MusicPro Django 8000" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow -ErrorAction SilentlyContinue | Out-Null
    } catch {}

    $cmdMusicProNet = "cd '$BackendDir'; .\venv\Scripts\Activate.ps1; `$env:ALLOWED_HOSTS='*'; `$env:PARTNER_API_URL='http://${ipCompanero}:8000'; `$env:PARTNER_API_USER='$UsuarioPartner'; `$env:PARTNER_API_PASSWORD='$ClavePartner'; python manage.py runserver 0.0.0.0:8000"
    Start-Process powershell -ArgumentList "-NoExit", "-Command", $cmdMusicProNet
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$FrontendDir'; npm run dev"

    Write-Host "Tu servidor escucha en: http://${miIp}:8000 (Usuario para tu compaÃ±ero: partner_bodega / MusicPro2026!)" -ForegroundColor Green
}
