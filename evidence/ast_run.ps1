param([ValidateSet('old','new','probe')][string]$Group,[switch]$Budget)
$ErrorActionPreference='Stop'
$dir=(Resolve-Path data/astlab).Path
$recent=$Group -ne 'old'
$cases=Import-Csv evidence/ast_sample.csv | Where-Object { $_.selected -eq '1' -and ($_.version.StartsWith('4.') -eq $recent) } | ForEach-Object { $_.task.Split('-')[-1] }
$budgetFlag=[int]$Budget.IsPresent
$logName=if ($Budget) {"budget-$Group"} else {$Group}
$probe=[int]($Group -eq 'probe')
if ($probe) { $cases=@('15695') }
if ($recent) {
    $image='python:3.11-slim@sha256:460ebf263e489b10d56154d7e3f4380623a3dbbb28c1c71d49a0a9766864801d'
    $lock='matrix_new.txt'
    $folder='new'
} else {
    $image='python:3.7-slim@sha256:b53f496ca43e5af6994f8e316cf03af31050bf7944e0e4a308ad86c001cf028b'
    $lock='ab_requirements.txt'
    $folder='wheels'
}
$wheelDir=(Resolve-Path "data/ab/$folder").Path
$expected=Get-Content "evidence/$lock" | ForEach-Object {($_ -split 'sha256:')[-1]}
$actual=Get-ChildItem "$wheelDir/*.whl"|Get-FileHash -Algorithm SHA256|ForEach-Object {$_.Hash.ToLowerInvariant()}
if (Compare-Object $expected $actual) {throw 'Wheel manifest mismatch'}
Get-Content -Raw evidence/ast_runner.py | docker run -e "BUDGET=$budgetFlag" -e "PROBE=$probe" --rm -i --network none --read-only --cap-drop ALL --security-opt no-new-privileges --memory 2g --cpus 2 --pids-limit 96 --user 65534:65534 --tmpfs /tmp:rw,size=1000m,mode=1777 --mount "type=bind,source=$dir,target=/inputs,readonly" --mount "type=bind,source=$wheelDir,target=/wheels,readonly" $image python - $cases 2>&1 | Tee-Object -FilePath "data/ast-$logName.log" | Select-String '^RUN'
if ($LASTEXITCODE -ne 0) {throw 'Container failed'}
