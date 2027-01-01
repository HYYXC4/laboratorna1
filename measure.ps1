# Server must already be running: uv run uvicorn app.main:app --port 8000 --workers 4
$U = "http://127.0.0.1:8000"
New-Item -ItemType Directory -Force measurements | Out-Null

@(
  "cores: $env:NUMBER_OF_PROCESSORS"
  "os: $((Get-CimInstance Win32_OperatingSystem).Caption)"
  "python: $(uv run python --version)"
  "hey: v0.1.2"
  "uvicorn workers: 4"
  "background: (fill in)"
) | Set-Content -Encoding utf8 measurements\env.txt

function Run-Load($name, $path, $seconds, $run) {
    $hey = Start-Process .\hey.exe -ArgumentList "-z ${seconds}s -c 50 $U$path" `
        -PassThru -NoNewWindow -RedirectStandardOutput "measurements\${name}_$run.txt"
    $log = @()
    Start-Sleep 3
    while (-not $hey.HasExited) {
        $health = curl.exe -s -o NUL -w "%{time_total}" "$U/health"
        $headers = curl.exe -s -D - -o NUL "$U$path" | Select-String "x-process-time|x-cpu-share"
        $log += "health=${health}s  $($headers -join '  ')"
        Start-Sleep 1
    }
    $log | Set-Content -Encoding utf8 "measurements\canary_${name}_$run.txt"
    Write-Host "done: $name run $run"
}

foreach ($i in 1..3) {
    Run-Load "sync" "/sync" 60 $i
    Run-Load "async" "/async" 30 $i
    Run-Load "hash" "/hash" 30 $i
}

Select-String -Path measurements\sync_*.txt, measurements\async_*.txt, measurements\hash_*.txt `
    -Pattern "Requests/sec| 50% in| 95% in| 99% in|\[\d{3}\]" |
    ForEach-Object { "$($_.Filename): $($_.Line.Trim())" }
