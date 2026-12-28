param([ValidateSet('initial','older','recent','commands')][string]$Group,[switch]$Official)
$ErrorActionPreference = 'Stop'
$inputDir = (Resolve-Path 'data/ab').Path
$image = 'python:3.7-slim@sha256:b53f496ca43e5af6994f8e316cf03af31050bf7944e0e4a308ad86c001cf028b'
$cases = @('13124','13328','11149','13925')
if ($Group -eq 'older') { $cases = @('13406','13568') }
if ($Group -eq 'commands') { $cases = @('11749') }
if ($Group -eq 'recent') {
    $cases = @('15851','16429','16642')
    $image = 'python:3.11-slim@sha256:460ebf263e489b10d56154d7e3f4380623a3dbbb28c1c71d49a0a9766864801d'
}
$lock = if ($Group -eq 'recent') { 'matrix_new.txt' } else { 'ab_requirements.txt' }
$folder = if ($Group -eq 'recent') { 'new' } else { 'wheels' }
$expected = Get-Content "evidence/$lock" | ForEach-Object { ($_ -split 'sha256:')[-1] }
$actual = Get-ChildItem "$inputDir/$folder/*.whl" | Get-FileHash -Algorithm SHA256 | ForEach-Object { $_.Hash.ToLowerInvariant() }
if (Compare-Object $expected $actual) { throw 'Unexpected wheel manifest' }
$common = (Get-Content -Raw evidence/ab_runner.py).Split('def run(case):')[0]
$script = $common + (Get-Content -Raw evidence/matrix_runner.py).Replace('from ab_runner import root,tmp,specs,patch,blob','')
$flag = [int]$Official.IsPresent
$script | docker run -e "OFFICIAL=$flag" --rm -i --network none --read-only --cap-drop ALL --security-opt no-new-privileges --memory 2g --cpus 2 --pids-limit 96 --user 65534:65534 --tmpfs /tmp:rw,exec,size=1250m,mode=1777 --mount "type=bind,source=$inputDir,target=/inputs,readonly" $image python - $cases 2>&1 | Tee-Object -FilePath "data/matrix-$Group-$flag.txt" | Select-String '^ROW|^AssertionError|^FileNotFoundError|^ValueError'
if ($LASTEXITCODE -ne 0) { throw 'Container failed' }
