# Run ONCE on the OFFICE PC. Installs ComfyUI-ReActor (face lock for videos) for Comfy Desktop. Personal use.
$ErrorActionPreference = "Stop"
$roots = @("$env:LOCALAPPDATA\Comfy-Desktop") | Where-Object { Test-Path $_ }
$cn = Get-ChildItem $roots -Recurse -Directory -Filter custom_nodes -ErrorAction SilentlyContinue | Where-Object { $_.FullName -notmatch "\\node_modules\\|\\\.venv\\|\\site-packages\\" } | Sort-Object { (Get-ChildItem $_.FullName -Directory -ErrorAction SilentlyContinue | Measure-Object).Count } -Descending | Select-Object -First 1
if (-not $cn) { throw "custom_nodes not found. Send me a screenshot." }
$comfy = Split-Path $cn.FullName -Parent
$models = "$comfy\models"
Write-Host "ComfyUI: $comfy"
$py = "$comfy\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "python not found at $py" }
& $py --version
# safety backup of installed packages
$bk = "$env:USERPROFILE\Desktop\comfy-pip-freeze-before-reactor.txt"
& $py -m pip freeze | Out-File $bk -Encoding ascii
Write-Host "Backup of package list: $bk"

# node
if (-not (Test-Path "$($cn.FullName)\ComfyUI-ReActor")) {
  $zip = "$env:TEMP\reactor.zip"
  curl.exe -L --fail -o $zip https://github.com/Gourieff/ComfyUI-ReActor/archive/refs/heads/main.zip
  Expand-Archive $zip -DestinationPath $cn.FullName -Force
  Rename-Item "$($cn.FullName)\ComfyUI-ReActor-main" "ComfyUI-ReActor"
  Remove-Item $zip
}
# dependencies (the node's own installer picks a matching insightface wheel)
Push-Location "$($cn.FullName)\ComfyUI-ReActor"
& $py install.py
$rc = $LASTEXITCODE
Pop-Location
& $py -c "import insightface, onnxruntime; print('insightface', insightface.__version__, '| onnxruntime', onnxruntime.__version__)"
if ($LASTEXITCODE -ne 0) { Write-Host "!! insightface failed to import. Send me a screenshot of everything above."; exit 1 }

# models
$hf = "https://huggingface.co/datasets/Gourieff/ReActor/resolve/main/models"
New-Item -ItemType Directory -Force "$models\insightface", "$models\facerestore_models" | Out-Null
curl.exe -L --fail -C - --retry 5 -o "$models\insightface\inswapper_128.onnx" "$hf/inswapper_128.onnx"
curl.exe -L --fail -C - --retry 5 -o "$models\facerestore_models\GFPGANv1.4.pth" "$hf/facerestore_models/GFPGANv1.4.pth"
Write-Host ""
Write-Host "DONE. Now Quit Comfy (menu, Quit Comfy) and open it again."
