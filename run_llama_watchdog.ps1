$useCpu = $false
while ($true) {
    if ($useCpu) {
        Write-Host "[llama_watchdog] Starting llama-server (CPU fallback) on port 8088..."
        & "F:\AetherMind_LLM\bin\llama-server.exe" -m "F:\AetherMind_LLM\models\Qwen3-0.6B-Q8_0.gguf" -ngl 0 --device none -c 12288 -np 6 --port 8088 --host 127.0.0.1 --jinja --no-webui
    } else {
        Write-Host "[llama_watchdog] Starting llama-server (Vulkan) on port 8088..."
        & "F:\AetherMind_LLM\bin\llama-server.exe" -m "F:\AetherMind_LLM\models\Qwen3-0.6B-Q8_0.gguf" -ngl 99 -c 12288 -np 6 --port 8088 --host 127.0.0.1 --jinja --no-webui
        if ($LASTEXITCODE -ne 0) {
            Write-Host "[llama_watchdog] Vulkan failed (exit $LASTEXITCODE); switching to CPU fallback (-ngl 0 --device none)."
            $useCpu = $true
        }
    }
    Write-Host "[llama_watchdog] llama-server exited with code $LASTEXITCODE. Restarting in 2s..."
    Start-Sleep -Seconds 2
}
