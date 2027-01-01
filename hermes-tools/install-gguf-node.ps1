# Run ONCE on the OFFICE PC. Installs the ComfyUI-GGUF custom node for Comfy Desktop (free, no Manager needed).
$ErrorActionPreference = "Stop"
$roots = @("$env:LOCALAPPDATA\Comfy-Desktop", "$env:LOCALAPPDATA\Programs\ComfyUI", "$env:APPDATA\Comfy Desktop", "$env:APPDATA\ComfyUI") | Where-Object { Test-Path $_ }
Write-Host "Searching: $($roots -join ', ')"
$cn = @()
foreach ($r in $roots) { $cn += Get-ChildItem $r -Recurse -Directory -Filter custom_nodes -ErrorAction SilentlyContinue | Where-Object { $_.FullName -notmatch "\\node_modules\\|\\\.venv\\|\\site-packages\\" } }
if (-not $cn) { throw "No custom_nodes folder found. Send me a screenshot." }
$cn | ForEach-Object { "found: $($_.FullName)  (items: $((Get-ChildItem $_.FullName -Directory -ErrorAction SilentlyContinue | Measure-Object).Count))" }
$target = ($cn | Sort-Object { (Get-ChildItem $_.FullName -Directory -ErrorAction SilentlyContinue | Measure-Object).Count } -Descending | Select-Object -First 1).FullName
Write-Host "Using: $target"
if (-not (Test-Path "$target\ComfyUI-GGUF")) {
  $zip = "$env:TEMP\comfyui-gguf.zip"
  curl.exe -L --fail -o $zip https://github.com/city96/ComfyUI-GGUF/archive/refs/heads/main.zip
  Expand-Archive $zip -DestinationPath $target -Force
  Rename-Item "$target\ComfyUI-GGUF-main" "ComfyUI-GGUF"
  Remove-Item $zip
}
# the "gguf" python package inside ComfyUI's own python
$pys = foreach ($r in $roots) { Get-ChildItem $r -Recurse -Filter python.exe -ErrorAction SilentlyContinue | Where-Object { $_.FullName -match "\\\.venv\\Scripts\\|\\venv\\Scripts\\|\\python_embeded\\" } }
$py = $pys | Select-Object -First 1
if ($py) {
  Write-Host "Python: $($py.FullName)"
  & $py.FullName -m pip install gguf
  if ($LASTEXITCODE -ne 0) { $uv = Get-ChildItem $roots -Recurse -Filter uv.exe -ErrorAction SilentlyContinue | Select-Object -First 1; if ($uv) { & $uv.FullName pip install --python $py.FullName gguf } }
} else { Write-Host "NOTE: ComfyUI python not found; if the node errors after restart, send me a screenshot." }
Write-Host ""
Write-Host "DONE. Now Quit Comfy (menu, Quit Comfy) and open it again."
