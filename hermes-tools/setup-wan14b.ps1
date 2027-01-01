# Run ONCE on the OFFICE PC (PowerShell). Installs ComfyUI-GGUF and downloads Wan 2.2 14B I2V (Q5_K_M) + speed LoRAs + VAE.
$ErrorActionPreference = "Stop"
Write-Host "Looking for your ComfyUI folder..."
$models = $null
# 1) from the running ComfyUI process (--base-directory)
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match "main\.py" -and $_.CommandLine -match "base-directory" } | ForEach-Object {
  if (-not $models -and $_.CommandLine -match '--base-directory\s+"?([^"]+?)"?(\s+--|\s*$)') { $c = $Matches[1].Trim() + "\models"; if (Test-Path $c) { $models = $c } }
}
# 2) search every drive for a model we know you have
if (-not $models) {
  $drives = (Get-PSDrive -PSProvider FileSystem | Where-Object { $_.Root -match "^[A-Z]:\\$" }).Root
  foreach ($n in "z_image_turbo_bf16.safetensors","wan2.2_vae.safetensors","qwen_3_4b.safetensors") {
    $hit = Get-ChildItem $drives -Recurse -Filter $n -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($hit) { $i = $hit.FullName.ToLower().LastIndexOf("\models\"); if ($i -ge 0) { $models = $hit.FullName.Substring(0, $i + 7); break } }
  }
}
if (-not $models) { throw "Could not find the ComfyUI models folder. Send me a screenshot." }
$base = Split-Path $models -Parent
Write-Host "ComfyUI models: $models"
$dirs = @{ unet = "$models\unet"; loras = "$models\loras"; vae = "$models\vae" }
$dirs.Values | ForEach-Object { New-Item -ItemType Directory -Force $_ | Out-Null }

# 1) ComfyUI-GGUF node (zip, no git needed)
$cn = "$base\custom_nodes"
New-Item -ItemType Directory -Force $cn | Out-Null
if (-not (Test-Path "$cn\ComfyUI-GGUF")) {
  $zip = "$env:TEMP\comfyui-gguf.zip"
  curl.exe -L --fail -o $zip https://github.com/city96/ComfyUI-GGUF/archive/refs/heads/main.zip
  Expand-Archive $zip -DestinationPath $cn -Force
  Rename-Item "$cn\ComfyUI-GGUF-main" "ComfyUI-GGUF"
  Remove-Item $zip
}
# python package "gguf" for ComfyUI's own python
$py = @("$base\.venv\Scripts\python.exe", "$base\venv\Scripts\python.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if ($py) { & $py -m pip install gguf } else { Write-Host "NOTE: ComfyUI python not found. If the node shows an error after restart, send me a screenshot." }

# 2) files (resumable: run again if it stops)
$hf = "https://huggingface.co"
$files = @(
  @("$($dirs.unet)\Wan2.2-I2V-A14B-HighNoise-Q5_K_M.gguf", "$hf/QuantStack/Wan2.2-I2V-A14B-GGUF/resolve/main/HighNoise/Wan2.2-I2V-A14B-HighNoise-Q5_K_M.gguf"),
  @("$($dirs.unet)\Wan2.2-I2V-A14B-LowNoise-Q5_K_M.gguf",  "$hf/QuantStack/Wan2.2-I2V-A14B-GGUF/resolve/main/LowNoise/Wan2.2-I2V-A14B-LowNoise-Q5_K_M.gguf"),
  @("$($dirs.vae)\Wan2.1_VAE.safetensors",                  "$hf/QuantStack/Wan2.2-I2V-A14B-GGUF/resolve/main/VAE/Wan2.1_VAE.safetensors"),
  @("$($dirs.loras)\wan2.2_i2v_A14b_high_noise_lora_rank64_lightx2v_4step_1022.safetensors", "$hf/lightx2v/Wan2.2-Distill-Loras/resolve/main/wan2.2_i2v_A14b_high_noise_lora_rank64_lightx2v_4step_1022.safetensors"),
  @("$($dirs.loras)\wan2.2_i2v_A14b_low_noise_lora_rank64_lightx2v_4step_1022.safetensors",  "$hf/lightx2v/Wan2.2-Distill-Loras/resolve/main/wan2.2_i2v_A14b_low_noise_lora_rank64_lightx2v_4step_1022.safetensors")
)
foreach ($f in $files) {
  Write-Host "Downloading $(Split-Path $f[0] -Leaf) ..."
  curl.exe -L --fail -C - --retry 5 -o $f[0] $f[1]
  if ($LASTEXITCODE -ne 0) { throw "Download failed: $($f[1])" }
}
Write-Host ""
Write-Host "DONE. Now CLOSE ComfyUI Desktop completely and open it again."
