#requires -Version 5.1
<#
.SYNOPSIS
C3X_SHARD_RUNNER.ps1 -- repo-native push-type sharded runner for C3X data expansion.

.DESCRIPTION
Runs one shard of games through research/active/sharded_runner/c3x_shard_core.py.
The checkout is $env:USERPROFILE\Documents\C3X; git pull is the only install step.
Modes:
  exploratory  (row tag exploratory_unpatched) unpatched engines under
               $env:LOCALAPPDATA\Programs\LucasChessR\bin\OS\win32\Engines
  g1_strict    patched Stockfish 16 (bench 2,593,605) + patched Stockfish 17.1
               (bench 2,030,154); any bench/SHA-256 pin mismatch stops before game 1
Results: research/active/sharded_runner/results/<stem>.jsonl and <stem>_summary.json
         (small files). -PublishResults commits and pushes those two files to main.
         -Cleanup removes the gitignored tmp/shard_runner folder and __pycache__.
#>
[CmdletBinding()]
param(
    [ValidateSet('exploratory', 'g1_strict')]
    [string]$Mode = 'exploratory',
    [string]$PgnPath = '',
    [int]$ShardIndex = 0,
    [int]$ShardCount = 1,
    [int]$BlockStart = 0,
    [int]$BlockEnd = 0,
    [switch]$Resume,
    [switch]$DryRun,
    [switch]$Cleanup,
    [switch]$PublishResults,
    [switch]$Aggregate,
    [int]$Threads = 1,
    [int]$MovetimeMs = 1500,
    [int]$MaxDepth = 18,
    [string]$EngineId = 'SF19',
    [string]$EnginePath = '',
    [string]$EngineArg = '',
    [string]$Sf16Path = '',
    [string]$Sf17Path = '',
    [string]$Sf16Sha256 = '320769e0d1d29e95200fb8d0d295a9241de1377fd9e8d08dd4e3a755fdea9fee',
    [string]$Sf17Sha256 = '',
    [string]$ExcludeFile = '',
    [string]$PythonPath = ''
)

$ErrorActionPreference = 'Stop'
$RepoRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..\..')).Path
$CoreScript = Join-Path $PSScriptRoot 'c3x_shard_core.py'
$AggregateScript = Join-Path $PSScriptRoot 'c3x_shard_aggregate.py'
$ResultsDir = Join-Path $PSScriptRoot 'results'
$TmpDir = Join-Path $RepoRoot 'tmp\shard_runner'
$EngineRoot = Join-Path $env:LOCALAPPDATA 'Programs\LucasChessR\bin\OS\win32\Engines'
$script:PythonExe = ''

function Mask-Home {
    param([string]$Text)
    if ([string]::IsNullOrEmpty($Text)) { return '' }
    $out = $Text
    if ($env:USERPROFILE) {
        $out = [regex]::Replace($out, [regex]::Escape($env:USERPROFILE), '<USER_HOME>', 'IgnoreCase')
        $slash = ($env:USERPROFILE -replace '\\', '/')
        $out = [regex]::Replace($out, [regex]::Escape($slash), '<USER_HOME>', 'IgnoreCase')
    }
    return $out
}

function Resolve-Python {
    if ($PythonPath) {
        if (-not (Test-Path -LiteralPath $PythonPath -PathType Leaf)) {
            throw ('PYTHON_NOT_FOUND: ' + (Mask-Home $PythonPath))
        }
        return $PythonPath
    }
    $venv = Join-Path $RepoRoot '.venv\Scripts\python.exe'
    if (Test-Path -LiteralPath $venv -PathType Leaf) { return $venv }
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    throw 'PYTHON_NOT_FOUND: create .venv (py -3.12 -m venv .venv) or pass -PythonPath'
}

function Remove-TempFolders {
    $targets = @($TmpDir, (Join-Path $PSScriptRoot '__pycache__'))
    foreach ($t in $targets) {
        if (Test-Path -LiteralPath $t) {
            Remove-Item -LiteralPath $t -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
    $tmpParent = Join-Path $RepoRoot 'tmp'
    if (Test-Path -LiteralPath $tmpParent) {
        $left = @(Get-ChildItem -LiteralPath $tmpParent -Force -ErrorAction SilentlyContinue)
        if ($left.Count -eq 0) { Remove-Item -LiteralPath $tmpParent -Force -ErrorAction SilentlyContinue }
    }
    Write-Host ('CLEANUP: removed tmp/shard_runner and __pycache__ under the sharded_runner folder')
}

function Resolve-ExploratoryEngine {
    if ($EnginePath) {
        if (-not (Test-Path -LiteralPath $EnginePath -PathType Leaf)) {
            throw ('ENGINE_MISSING: ' + (Mask-Home $EnginePath))
        }
        return @{ Path = (Resolve-Path -LiteralPath $EnginePath).Path; Arg = $EngineArg }
    }
    $table = @{
        'SF19' = @{ Exe = 'stockfish\stockfish-windows-x86-64-universal.exe'; Weights = $false }
        'SF-dev-20261226' = @{ Exe = 'stockfish dev-20261226-2ff5946d\stockfish-windows-x86-64-universal.exe'; Weights = $false }
        'Komodo-Dragon' = @{ Exe = 'komodo\dragon-64bit-avx2.exe'; Weights = $false }
        'Lc0-dnnl' = @{ Exe = 'lc0 v0.33.0-rc0-dnnl\lc0.exe'; Weights = $true }
    }
    if (-not $table.ContainsKey($EngineId)) {
        $known = ($table.Keys | Sort-Object) -join ', '
        throw ('UNKNOWN_ENGINE_ID: ' + $EngineId + ' (known: ' + $known + ')')
    }
    $entry = $table[$EngineId]
    $exe = Join-Path $EngineRoot $entry.Exe
    if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) {
        throw ('ENGINE_MISSING: ' + (Mask-Home $exe))
    }
    $arg = $EngineArg
    if ($entry.Weights) {
        $candidates = @(
            (Join-Path $EngineRoot 'lc0 v0.33.0-rc0-dnnl\791556.pb.gz'),
            (Join-Path $EngineRoot 'lc0\791556.pb.gz')
        )
        $weights = ''
        foreach ($c in $candidates) {
            if (Test-Path -LiteralPath $c -PathType Leaf) { $weights = $c; break }
        }
        if (-not $weights) {
            throw ('WEIGHTS_MISSING: 791556.pb.gz not found under ' + (Mask-Home $EngineRoot))
        }
        if (-not $arg) { $arg = ('--weights=' + $weights) }
    }
    return @{ Path = $exe; Arg = $arg }
}

function Publish-Results {
    param(
        [string]$RowsFile,
        [string]$SummaryFile,
        [string]$ModeTag,
        [string]$RowsTotal
    )
    $relDir = 'research/active/sharded_runner/results'
    $rowsRel = $relDir + '/' + $RowsFile
    $summaryRel = $relDir + '/' + $SummaryFile
    & git -C $RepoRoot add -- $rowsRel $summaryRel
    if ($LASTEXITCODE -ne 0) { throw 'GIT_ADD_FAILED' }
    $changed = & git -C $RepoRoot status --porcelain -- $rowsRel $summaryRel
    if (-not $changed) {
        Write-Host 'PUBLISH: nothing new to commit'
        return $true
    }
    $msg = 'Add shard results: ' + $ModeTag + ' ' + $RowsFile + ' (' + $RowsTotal + ' rows)'
    & git -C $RepoRoot -c 'user.name=WhoSia' -c 'user.email=71053804+WhoSia@users.noreply.github.com' commit -m $msg -- $rowsRel $summaryRel
    if ($LASTEXITCODE -ne 0) { throw 'GIT_COMMIT_FAILED' }
    $check = Join-Path $RepoRoot 'scripts\check_commit_identity.py'
    if (Test-Path -LiteralPath $check -PathType Leaf) {
        & $script:PythonExe $check 'HEAD~1..HEAD'
        if ($LASTEXITCODE -ne 0) { throw 'COMMIT_IDENTITY_FAILED' }
    }
    & git -C $RepoRoot push origin HEAD:main
    if ($LASTEXITCODE -ne 0) {
        Write-Host 'PUBLISH_HOLD: push was rejected. Run git pull --rebase in the repo, then push again.'
        return $false
    }
    $sha = (& git -C $RepoRoot rev-parse --short HEAD)
    Write-Host ('PUBLISH: pushed ' + $sha + ' -> ' + $rowsRel)
    return $true
}

if ($Cleanup -and -not $PgnPath) {
    Remove-TempFolders
    exit 0
}

if (-not $PgnPath) {
    Write-Host 'USAGE: C3X_SHARD_RUNNER.ps1 -PgnPath <file.pgn> [-Mode exploratory|g1_strict] [-ShardIndex 0 -ShardCount 4] [-DryRun] [-Resume] [-PublishResults] [-Cleanup] [-Aggregate]'
    exit 2
}

if (-not (Test-Path -LiteralPath $PgnPath -PathType Leaf)) {
    Write-Host ('PGN_MISSING: ' + (Mask-Home $PgnPath))
    exit 2
}

$script:PythonExe = Resolve-Python
$common = @(
    '--mode', $Mode, '--pgn', $PgnPath, '--results-dir', $ResultsDir,
    '--shard-index', [string]$ShardIndex, '--shard-count', [string]$ShardCount,
    '--block-start', [string]$BlockStart, '--block-end', [string]$BlockEnd,
    '--threads', [string]$Threads, '--movetime-ms', [string]$MovetimeMs,
    '--max-depth', [string]$MaxDepth
)
if ($ExcludeFile) { $common += @('--exclude-file', $ExcludeFile) }

if ($Mode -eq 'g1_strict') {
    if (-not $Sf16Path -or -not $Sf17Path) {
        Write-Host 'FAIL_CLOSED: g1_strict needs -Sf16Path and -Sf17Path (patched Stockfish 16 and 17.1).'
        exit 2
    }
    if (-not $Sf17Sha256) {
        Write-Host 'FAIL_CLOSED: g1_strict needs -Sf17Sha256; no patched 17.1 binary hash is recorded in the repo yet.'
        exit 2
    }
    $common += @('--sf16', $Sf16Path, '--sf17', $Sf17Path, '--sf16-sha256', $Sf16Sha256, '--sf17-sha256', $Sf17Sha256)
} else {
    $eng = Resolve-ExploratoryEngine
    $common += @('--engine-id', $EngineId, '--engine', $eng.Path)
    if ($eng.Arg) { $common += @('--engine-arg', $eng.Arg) }
}

if ($DryRun) {
    Write-Host ('DRYRUN: mode=' + $Mode + ' pgn=' + (Mask-Home $PgnPath) + ' python=' + (Mask-Home $script:PythonExe))
    & $script:PythonExe $CoreScript 'plan' @common
    exit $LASTEXITCODE
}

$runArgs = @('run') + $common
if ($Resume) { $runArgs += '--resume' }
$raw = & $script:PythonExe $CoreScript @runArgs
$code = $LASTEXITCODE
if ($code -ne 0) {
    Write-Host ('RUN_FAIL_CLOSED: exit ' + $code + '. No rows were written when the bench or SHA-256 gate failed.')
    exit $code
}

$text = ($raw -join "`n")
$summary = $text | ConvertFrom-Json
$rowsFile = [string]$summary.outputs.rows_file
$summaryFile = [string]$summary.outputs.summary_file
$rowsRel = 'research/active/sharded_runner/results/' + $rowsFile
Write-Host ('RUN OK: mode=' + $summary.mode + ' rows=' + $summary.rows_total + ' missing_share=' + $summary.missing_share + ' cap_ok=' + $summary.missing_cap_ok)
Write-Host ('ROWS: ' + $rowsRel)
Write-Host ('SUMMARY: research/active/sharded_runner/results/' + $summaryFile)

if ($Aggregate) {
    & $script:PythonExe $AggregateScript '--results-dir' $ResultsDir
    if ($LASTEXITCODE -ne 0) {
        Write-Host ('AGGREGATE_HOLD: exit ' + $LASTEXITCODE + ' (see AGGREGATE_BRIEF.md)')
    }
}

if ($PublishResults) {
    $published = Publish-Results -RowsFile $rowsFile -SummaryFile $summaryFile -ModeTag ([string]$summary.mode) -RowsTotal ([string]$summary.rows_total)
    if (-not $published) { exit 1 }
}

if ($Cleanup) {
    Remove-TempFolders
}

exit 0
