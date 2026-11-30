$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Push-Location $repoRoot
try {
    $versionProbe = "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}'); raise SystemExit(0 if sys.version_info >= (3, 12) else 1)"
    $pythonExe = $null
    $pythonPrefix = @()

    $pyLauncher = Get-Command py -ErrorAction SilentlyContinue
    if ($pyLauncher) {
        & $pyLauncher.Source -3.12 -c $versionProbe *> $null
        if ($LASTEXITCODE -eq 0) {
            $pythonExe = $pyLauncher.Source
            $pythonPrefix = @("-3.12")
        }
    }

    if (-not $pythonExe) {
        foreach ($name in @("python3.12", "python3", "python")) {
            $candidate = Get-Command $name -ErrorAction SilentlyContinue
            if (-not $candidate) {
                continue
            }
            & $candidate.Source -c $versionProbe *> $null
            if ($LASTEXITCODE -eq 0) {
                $pythonExe = $candidate.Source
                break
            }
        }
    }

    if (-not $pythonExe) {
        throw "Python 3.12+ was not found. Install it, or make `py -3.12` / `python` available."
    }

    $env:PYTHONUTF8 = "1"
    $env:PYTHONIOENCODING = "utf-8"
    $bootstrap = Join-Path $repoRoot "scripts\bootstrap_demo.py"
    $arguments = @($pythonPrefix) + @($bootstrap)
    & $pythonExe @arguments
    $exitCode = $LASTEXITCODE
}
finally {
    Pop-Location
}

exit $exitCode
