# Installs the Bobby chess engine for the current user.
#
#   irm https://__OWNER_LC__.github.io/Bobby/install.ps1 | iex
#
# Picks the build for this processor, checks its SHA-256 against the published list, and runs the
# engine once. Needs no administrator rights. Everything goes to %LOCALAPPDATA%\Programs\Bobby.
# Source: https://github.com/__OWNER__/Bobby/blob/main/site/install.ps1

& {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'   # the progress bar slows downloads down a lot
    $version = '0.1.0'
    $base = if ($env:BOBBY_BASE_URL) { $env:BOBBY_BASE_URL } else { "https://github.com/__OWNER__/Bobby/releases/download/v$version" }
    $home_ = if ($env:BOBBY_HOME) { $env:BOBBY_HOME } else { Join-Path $env:LOCALAPPDATA 'Programs\Bobby' }

    if (-not [Environment]::Is64BitOperatingSystem) { throw 'Bobby needs a 64-bit version of Windows.' }
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

    function Save-File($url, $path) {
        try { Invoke-WebRequest $url -OutFile $path -UseBasicParsing } catch { throw "Could not download $url" }
    }

    # Fastest build first. The ones that do not run on this processor are skipped.
    $cpu = Add-Type -PassThru -Namespace BobbyInstall -Name Cpu -MemberDefinition '[DllImport("kernel32.dll")] public static extern bool IsProcessorFeaturePresent(uint feature);'
    $builds = @('windows-x86-64')
    if ($env:PROCESSOR_ARCHITECTURE -ne 'ARM64') {
        if ($cpu::IsProcessorFeaturePresent(40)) { $builds = @('windows-x86-64-avx2') + $builds }        # AVX2
        if ($cpu::IsProcessorFeaturePresent(41)) { $builds = @('windows-x86-64-avx512icl') + $builds }   # AVX-512
    }

    $tmp = Join-Path ([IO.Path]::GetTempPath()) ('bobby-' + [Guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $tmp | Out-Null
    try {
        Save-File "$base/SHA256SUMS" "$tmp\SHA256SUMS"
        $sums = Get-Content "$tmp\SHA256SUMS"
        $installed = $false
        foreach ($build in $builds) {
            $name = "bobby-$version-$build"
            Write-Host "Downloading $name"
            Save-File "$base/$name.zip" "$tmp\$name.zip"
            $line = $sums | Where-Object { $_ -match "^([0-9a-f]{64})\s+\*?$([regex]::Escape("$name.zip"))$" } | Select-Object -First 1
            if (-not $line) { throw "No published checksum for $name.zip." }
            $have = (Get-FileHash "$tmp\$name.zip" -Algorithm SHA256).Hash.ToLower()
            if ($have -ne $line.Substring(0, 64)) { throw "The checksum of $name.zip is wrong. Nothing was installed." }
            Expand-Archive "$tmp\$name.zip" -DestinationPath $tmp -Force

            $test = try { 'compiler' | & "$tmp\$name\bobby.exe" 2>$null } catch { $null }
            if ($null -eq $test -or $LASTEXITCODE -ne 0 -or -not ($test -match 'Bobby')) {
                Write-Host 'This build does not run on your processor. Trying the next one.'
                continue
            }
            New-Item -ItemType Directory -Path $home_ -Force | Out-Null
            try { Copy-Item "$tmp\$name\*" $home_ -Force }
            catch { throw "Could not write to $home_. Close every program that is using Bobby, then try again." }
            $installed = $true
            break
        }
        if (-not $installed) { throw 'No build runs on this processor. You can build Bobby from source instead.' }
        Write-Host ''
        Write-Host "Bobby $version is installed. Add this file to your chess interface as a UCI engine:"
        Write-Host "  $(Join-Path $home_ 'bobby.exe')"
    }
    finally {
        Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
    }
}
