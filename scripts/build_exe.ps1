Param(
    [switch]$Clean,
    [switch]$Console
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$PyCandidates = @(
    (Join-Path $ProjectRoot ".venv\Scripts\python.exe"),
    (Join-Path (Split-Path -Parent $ProjectRoot) ".venv\Scripts\python.exe")
)

$Py = $null
foreach ($candidate in $PyCandidates) {
    if (Test-Path $candidate) {
        $Py = $candidate
        break
    }
}

if (-not $Py) {
    $tips = ($PyCandidates -join "`n - ")
    throw "未找到虚拟环境 Python，可检查以下路径：`n - $tips"
}

Write-Host ">>> 使用 Python: $Py"

& $Py -m pip install --upgrade pip
& $Py -m pip install -r requirements.txt
& $Py -m pip install pyinstaller

if ($Clean) {
    if (Test-Path ".\build") { Remove-Item ".\build" -Recurse -Force }
    if (Test-Path ".\dist") { Remove-Item ".\dist" -Recurse -Force }
}

if ($Console) {
    # 生成带控制台版本，便于看日志
    & $Py -m PyInstaller `
        --noconfirm `
        --clean `
        --name Seraphine `
        --icon "assets/icons/seraphine_round.ico" `
        --console `
        --add-data "assets/icons;assets/icons" `
        --add-data "assets/champion_zh_CN.json;assets" `
        --add-data "assets/champion_meta_zh_CN.json;assets" `
        --add-data "assets/summoner_spells_zh_CN.json;assets" `
        main.py
}
else {
    # 默认走 spec（无控制台）
    & $Py -m PyInstaller --noconfirm --clean .\seraphine.spec
}

Write-Host ""
Write-Host "✅ 构建完成：$ProjectRoot\dist\Seraphine\Seraphine.exe"
