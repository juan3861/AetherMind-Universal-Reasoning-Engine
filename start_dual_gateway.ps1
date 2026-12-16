param(
    [int]$LlmPort = 8088,
    [int]$ProxyPort = 8090,
    [string]$ModelPath = "F:\AetherMind_LLM\models\Qwen3-0.6B-Q8_0.gguf",
    [string]$LlamaExe = "F:\AetherMind_LLM\bin\llama-server.exe",
    [int]$CtxSize = 32768,
    [int]$ParallelSlots = 8,
    [switch]$EnsureWatchdog
)

$ErrorActionPreference = "Stop"
$LogDir = "F:\tools\forge_core\.scratch\gateway_logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

function Start-DetachedHiddenProcess([string]$CommandLine, [string]$WorkDir = "F:\AetherMind_Universal_Reasoning_Engine") {
    try {
        $startupClass = Get-CimClass -ClassName Win32_ProcessStartup
        $startup = New-CimInstance -CimClass $startupClass -ClientOnly
        $startup.ShowWindow = [uint16]0
        $res = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
            CommandLine = $CommandLine
            CurrentDirectory = $WorkDir
            ProcessStartupInformation = $startup
        }
        if ($res.ReturnValue -eq 0 -and $res.ProcessId) {
            return [int]$res.ProcessId
        }
    } catch {
        # Fallback below
    }
    $p = Start-Process -FilePath "cmd.exe" -ArgumentList @("/c", $CommandLine) -WorkingDirectory $WorkDir -WindowStyle Hidden -PassThru
    return $p.Id
}

function Test-LocalPort([int]$Port) {
    try {
        $resp = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/health" -TimeoutSec 8 -UseBasicParsing
        return ($resp.StatusCode -eq 200)
    } catch {
        return $false
    }
}

function Stop-StalePortServer([int]$Port) {
    Get-CimInstance Win32_Process -Filter "name='llama-server.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -like "*--port $Port*" } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Seconds 1
}

$env:VK_LOADER_LAYERS_DISABLE = "~all~"
Remove-Item Env:\LLAMA_ARG_REPACK -ErrorAction SilentlyContinue

Write-Host "[Supervisor] Verificando Llama Server :$LlmPort..."
if (-not (Test-LocalPort -Port $LlmPort)) {
    if (-not (Test-Path $LlamaExe)) { throw "llama-server not found: $LlamaExe" }
    if (-not (Test-Path $ModelPath)) { throw "Model GGUF not found: $ModelPath" }
    Stop-StalePortServer -Port $LlmPort
    Write-Host "[Supervisor] Iniciando Llama Server :$LlmPort destacado do Job Object (CPU AVX2 seguro)..."
    $ts2 = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
    $outLog = Join-Path $LogDir "llama_${LlmPort}_cpu_${ts2}.out.log"
    $errLog = Join-Path $LogDir "llama_${LlmPort}_cpu_${ts2}.err.log"
    $cmdLine = "cmd.exe /c `"set VK_LOADER_LAYERS_DISABLE=~all~&& `"$LlamaExe`" -m `"$ModelPath`" --host 127.0.0.1 --port $LlmPort -c 8192 -cram 0 --no-repack --parallel 2 --device none -ngl 0 -t 4 1>`"$outLog`" 2>`"$errLog`"`""
    $null = Start-DetachedHiddenProcess -CommandLine $cmdLine
    for ($i = 0; $i -lt 25; $i++) {
        Start-Sleep -Seconds 1
        if (Test-LocalPort -Port $LlmPort) { break }
    }
}

Write-Host "[Supervisor] Verificando AetherMind Proxy :$ProxyPort..."
if (-not (Test-LocalPort -Port $ProxyPort)) {
    $PyExe = (Get-Command python).Source
    $ProxyScript = "F:\AetherMind_Universal_Reasoning_Engine\reasoning_proxy_server.py"
    $ts = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
    $pOut = Join-Path $LogDir "proxy_${ProxyPort}_${ts}.out.log"
    $pErr = Join-Path $LogDir "proxy_${ProxyPort}_${ts}.err.log"
    $pxCmd = "cmd.exe /c `"`"$PyExe`" `"$ProxyScript`" --host 127.0.0.1 --port $ProxyPort --backend-url http://127.0.0.1:$LlmPort/v1 --quiet 1>`"$pOut`" 2>`"$pErr`"`""
    $null = Start-DetachedHiddenProcess -CommandLine $pxCmd
    for ($i = 0; $i -lt 20; $i++) {
        Start-Sleep -Seconds 1
        if (Test-LocalPort -Port $ProxyPort) { break }
    }
}

if ($EnsureWatchdog) {
    $existingWd = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match '^(powershell|pwsh)\.exe$' -and $_.CommandLine -like '*AETHER_DUAL_GATEWAY_WATCHDOG*' }
    if (-not $existingWd) {
        $psExe = (Get-Command powershell).Source
        $wdCmd = "`"$psExe`" -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -Command `"# AETHER_DUAL_GATEWAY_WATCHDOG`nwhile (`$true) { Start-Sleep -Seconds 20; & 'F:\AetherMind_Universal_Reasoning_Engine\start_dual_gateway.ps1' | Out-Null }`""
        $wdPid = Start-DetachedHiddenProcess -CommandLine $wdCmd
        Write-Host "[Supervisor] Watchdog autonomo destacado iniciado (PID=$wdPid)."
    } else {
        Write-Host "[Supervisor] Watchdog autonomo ja ativo."
    }
}

$llmOk = Test-LocalPort -Port $LlmPort
$pxOk = Test-LocalPort -Port $ProxyPort
Write-Host "[Supervisor] Status Final: LLM(:$LlmPort)=$llmOk | Proxy(:$ProxyPort)=$pxOk"
if (-not ($llmOk -and $pxOk)) { exit 1 }
exit 0
