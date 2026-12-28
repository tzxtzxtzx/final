$ErrorActionPreference = 'Stop'
$inputDir = (Resolve-Path 'data/ab').Path
$image = 'python:3.7-slim@sha256:b53f496ca43e5af6994f8e316cf03af31050bf7944e0e4a308ad86c001cf028b'
$cases = if ($args.Count) { $args } else { '11149','13925','13124','13328' }
Get-Content -Raw evidence/ab_runner.py | docker run --rm -i --network none --read-only --cap-drop ALL --security-opt no-new-privileges --memory 2g --cpus 2 --pids-limit 96 --user 65534:65534 --tmpfs /tmp:rw,exec,size=1250m,mode=1777 --mount "type=bind,source=$inputDir,target=/inputs,readonly" $image python - $cases 2>&1 | Tee-Object -FilePath data/ab-log.txt
if ($LASTEXITCODE -ne 0) { throw 'Container failed' }
