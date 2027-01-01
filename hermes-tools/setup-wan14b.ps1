# Run ONCE on the OFFICE PC (PowerShell). Downloads Wan 2.2 14B I2V (Q5_K_M) + speed LoRAs + VAE.
$ErrorActionPreference = "Stop"
Write-Host "Looking for your ComfyUI model folders..."
$cfg = Get-ChildItem "$env:APPDATA\Comfy Desktop\instance-model-paths\*.yaml" -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $cfg) { throw "No Comfy Desktop model-paths yaml found under $env:APPDATA. Send me a screenshot." }
Write-Host "Config: $($cfg.FullName)"
$yaml = Get-Content $cfg.FullName
$bp = $null
foreach ($l in $yaml) { if ($l -match '^\s*base_path:\s*(.+?)\s*$') { $bp = $Matches[1].Trim('"', "'"); break } }
$models = $null
if ($bp) { foreach ($c in @("$bp\models", $bp)) { if ((Test-Path "$c\checkpoints") -or (Test-Path "$c\diffusion_models") -or (Test-Path "$c\vae")) { $models = $c; break } } }
if (-not $models) { Write-Host "---- yaml ----"; $yaml; throw "Could not work out the models folder. Send me a screenshot of the text above." }
Write-Host "ComfyUI models: $models"
$dirs = @{ unet = "$models\unet"; loras = "$models\loras"; vae = "$models\vae" }
$dirs.Values | ForEach-Object { New-Item -ItemType Directory -Force $_ | Out-Null }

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
Write-Host "DONE (files downloaded). Next: install the ComfyUI-GGUF node from Manager, then restart ComfyUI."
