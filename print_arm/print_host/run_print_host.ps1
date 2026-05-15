# 使用 python.org 的 Python 3.12 虚拟环境启动（避免 Anaconda Python 与 Qt DLL 不兼容）
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

# ``print_arm/arm_motion``：包根目录，便于 ``import arm_motion``
$repoRoot = Split-Path $PSScriptRoot -Parent
$armMotionRoot = Join-Path $repoRoot "arm_motion"
if ($env:PYTHONPATH) {
    $env:PYTHONPATH = "$armMotionRoot;$env:PYTHONPATH"
} else {
    $env:PYTHONPATH = $armMotionRoot
}

$py312 = Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"
if (-not (Test-Path $py312)) {
    Write-Host "未找到 $py312 。请从 https://www.python.org/downloads/ 安装 Python 3.12（勾选 Add to PATH），或手动修改本脚本中的路径。"
    exit 1
}

if (-not (Test-Path ".\.venv312\Scripts\python.exe")) {
    Write-Host "正在创建 .venv312 …"
    & $py312 -m venv .venv312
    & .\.venv312\Scripts\pip.exe install -r requirements.txt
}

& .\.venv312\Scripts\python.exe -m print_host
