# Verify an NSIS or localized MSI candidate in the installed Windows WebView.
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$InstallerDirectory,
    [Parameter(Mandatory = $true)][ValidatePattern('^[0-9a-f]{40}$')][string]$ExpectedRevision,
    [Parameter(Mandatory = $true)][string]$EvidenceDirectory,
    [ValidateSet('de-DE', 'en-US', IgnoreCase = $false)][string]$MsiLocale,
    [string]$BaselineInstallerDirectory,
    [ValidatePattern('^[0-9a-f]{40}$')][string]$BaselineRevision
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

if ($env:RUNNER_ENVIRONMENT -ne 'github-hosted' -or
    $env:RUNNER_OS -ne 'Windows' -or $env:RUNNER_ARCH -ne 'X64') {
    throw 'The installed Windows writing check requires a fresh GitHub-hosted Windows x64 desktop.'
}
$evidencePath = [IO.Path]::GetFullPath($EvidenceDirectory)
if ((Split-Path -Parent $evidencePath) -ne [IO.Path]::GetFullPath($env:RUNNER_TEMP)) {
    throw 'Evidence must be a new directory in the isolated runner temporary directory.'
}

$target = 'x86_64-pc-windows-msvc'
if ($MsiLocale) {
    $kind = 'windows-msi'
    $scope = 'per-machine'
    $installRoot = $env:ProgramW6432
    $filenamePattern = '^Lixity_(?<version>[A-Za-z0-9._+-]+)_x64_' + [regex]::Escape($MsiLocale) + '\.msi$'
} else {
    $kind = 'windows-nsis'
    $scope = 'per-user'
    $installRoot = $env:LOCALAPPDATA
    $filenamePattern = '^Lixity_(?<version>[A-Za-z0-9._+-]+)_x64-setup\.exe$'
}

function Get-VerifiedInstaller([string]$Directory) {
    $manifest = Get-Content -LiteralPath (Join-Path $Directory "desktop-artifacts-$target.json") -Raw |
        ConvertFrom-Json
    if ($manifest.schema_version -ne 'lixity-desktop-artifacts/1' -or $manifest.target -ne $target) {
        throw 'Invalid Windows installer receipt.'
    }
    $entries = @($manifest.artifacts | Where-Object { $_.kind -ceq $kind })
    if ($MsiLocale) { $entries = @($entries | Where-Object { $_.filename -cmatch $filenamePattern }) }
    if ($entries.Count -ne 1) { throw "Expected one matching $kind installer in the candidate receipt." }
    $entry = $entries[0]
    $identity = [regex]::Match($entry.filename, $filenamePattern)
    if (!$identity.Success -or $entry.sha256 -cnotmatch '^[a-f0-9]{64}$') {
        throw "Invalid $kind entry in the candidate receipt."
    }
    $installer = Get-Item -LiteralPath (Join-Path $Directory $entry.filename)
    if ($installer.PSIsContainer -or ($installer.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
        $installer.Length -ne $entry.bytes) {
        throw "The $kind installer file does not match the candidate receipt."
    }
    $digest = (Get-FileHash -LiteralPath $installer.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($digest -cne $entry.sha256) { throw "The $kind installer checksum does not match the candidate receipt." }
    return [pscustomobject]@{
        filename = $entry.filename
        path = $installer.FullName
        bytes = $installer.Length
        sha256 = $digest
        version = $identity.Groups['version'].Value
    }
}

if ([bool]$BaselineInstallerDirectory -ne [bool]$BaselineRevision) {
    throw 'Supply both the baseline installer directory and its source revision.'
}
$candidate = Get-VerifiedInstaller $InstallerDirectory
$baselineInstaller = $null
$upgrade = $false
if ($BaselineInstallerDirectory) {
    $baselineInstaller = Get-VerifiedInstaller $BaselineInstallerDirectory
    if ($BaselineRevision -ceq $ExpectedRevision -or $baselineInstaller.sha256 -ceq $candidate.sha256) {
        throw 'The transition requires distinct Windows installer builds.'
    }
    $upgrade = $baselineInstaller.version -cne $candidate.version
    if ($upgrade -and ($baselineInstaller.version -cnotmatch '^\d+\.\d+\.\d+$' -or
        $candidate.version -cnotmatch '^\d+\.\d+\.\d+$' -or
        [version]$baselineInstaller.version -ge [version]$candidate.version)) {
        throw 'A version upgrade requires a higher three-part Windows installer version.'
    }
}
$app = Join-Path $installRoot 'Lixity\lixity-desktop.exe'
if (Test-Path -LiteralPath (Split-Path -Parent $app)) {
    throw 'The runner must start without a prior Lixity installation.'
}

$null = New-Item -ItemType Directory -Path $evidencePath
$project = Join-Path $env:RUNNER_TEMP ("lixity-writing-" + [Guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory -Path $project
$result = [ordered]@{
    revision = $ExpectedRevision
    installer = $candidate.filename
    installer_kind = $kind
    installer_locale = $MsiLocale
    installer_scope = $scope
    installer_bytes = $candidate.bytes
    sha256 = $candidate.sha256
    installed_executable = $app
    os = [Environment]::OSVersion.Version.ToString()
    stage = 'install'
    result = 'failed'
}
$appProcess = $null
$engine = $null
$listener = @()
$expectedPython = Join-Path (Split-Path -Parent $app) 'runtime\python\python.exe'
$title = 'Windows WebView2 Writing Check'
$windowTitle = "$title $([char]0x2014) Lixity"
$closing = 'The last bell rang.'
$added = 'The keeper shut the door.'
$baseline = (@(
    "# $title", '', '## Arrival', '', 'The harbour lights came on.', '',
    '## Departure', '', 'We waited until the fog cleared.', '', $closing, ''
) -join "`n")
$expectedText = $baseline.Replace($closing, "$added`n`n$closing")
$expectedBytes = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($expectedText))

function Write-Evidence([string]$Filename, $Data) {
    $json = $Data | ConvertTo-Json -Depth 6
    [IO.File]::WriteAllText((Join-Path $evidencePath $Filename), "$json`n")
}

function Wait-For([string]$Label, [scriptblock]$Probe, [int]$Seconds = 12) {
    $watch = [Diagnostics.Stopwatch]::StartNew()
    do {
        $found = & $Probe
        if ($found) { return $found }
        Start-Sleep -Milliseconds 250
    } while ($watch.Elapsed.TotalSeconds -lt $Seconds)
    throw "Timed out waiting for $Label."
}

function Project-Window {
    $appProcess.Refresh()
    if ($appProcess.HasExited) { throw 'Installed Lixity exited during the writing check.' }
    if ($appProcess.MainWindowHandle -ne [IntPtr]::Zero -and $appProcess.MainWindowTitle -ceq $windowTitle) {
        return [System.Windows.Automation.AutomationElement]::FromHandle($appProcess.MainWindowHandle)
    }
}

function Find-Control([string]$Id = '', [string]$Name = '', [switch]$Action, [switch]$MatchPrefix, [switch]$Editor) {
    $window = Project-Window
    if (!$window) { return }
    $nodes = $window.FindAll([System.Windows.Automation.TreeScope]::Descendants,
        [System.Windows.Automation.Condition]::TrueCondition)
    $named = @()
    foreach ($node in $nodes) {
        try {
            $current = $node.Current
            if ($Action -and (!$current.IsEnabled -or !$current.IsKeyboardFocusable)) { continue }
            if ($Editor) {
                $text = $null
                if ($current.ControlType -ne [System.Windows.Automation.ControlType]::Edit -or
                    !$node.TryGetCurrentPattern([System.Windows.Automation.TextPattern]::Pattern, [ref]$text)) { continue }
            }
            if ($Id -and $current.AutomationId -ceq $Id) { return $node }
            if ($Name -and ($current.Name -ceq $Name -or ($MatchPrefix -and ([string]$current.Name).StartsWith($Name)))) {
                $named += $node
            }
        } catch [System.Windows.Automation.ElementNotAvailableException] {
            continue
        }
    }
    if ($named.Count -eq 1) { return $named[0] }
}

function Current-WindowIsForeground {
    $window = Project-Window
    return $window -and ([LixityTestWindows]::GetForegroundWindow() -eq $appProcess.MainWindowHandle)
}

function Send-Focused($Control, [string]$Keys) {
    if (!(Current-WindowIsForeground) -or
        ![System.Windows.Automation.Automation]::Compare($Control, [System.Windows.Automation.AutomationElement]::FocusedElement)) {
        throw 'Keyboard input requires the confirmed control in the foreground synthetic window.'
    }
    [System.Windows.Forms.SendKeys]::SendWait($Keys)
}

function Invoke-Control([string]$Id = '', [string]$Name = '', [switch]$MatchPrefix, [switch]$Expand) {
    $node = Wait-For "$Id $Name" { Find-Control $Id $Name -Action -MatchPrefix:$MatchPrefix }
    if ($Expand) {
        $pattern = $null
        if ($node.TryGetCurrentPattern([System.Windows.Automation.ExpandCollapsePattern]::Pattern, [ref]$pattern)) {
            if ($pattern.Current.ExpandCollapseState -ne [System.Windows.Automation.ExpandCollapseState]::Expanded) {
                $pattern.Expand()
            }
            return
        }
    }
    $pattern = $null
    if ($node.TryGetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern, [ref]$pattern)) {
        $pattern.Invoke()
        return
    }
    $pattern = $null
    if ($node.TryGetCurrentPattern([System.Windows.Automation.TogglePattern]::Pattern, [ref]$pattern)) {
        $pattern.Toggle()
        return
    }
    $node.SetFocus()
    Send-Focused $node ' '
}

function Editor-TextPattern($Edit) {
    $pattern = $null
    if (!$Edit.TryGetCurrentPattern([System.Windows.Automation.TextPattern]::Pattern, [ref]$pattern)) {
        throw 'The installed WebView editor did not expose a UI Automation text range.'
    }
    return $pattern
}

function Save-WindowCapture([string]$Name) {
    if (!(Current-WindowIsForeground)) { return }
    $bounds = (Project-Window).Current.BoundingRectangle
    if ($bounds.Width -lt 100 -or $bounds.Height -lt 100) { return }
    $bitmap = New-Object Drawing.Bitmap ([int]$bounds.Width), ([int]$bounds.Height)
    try {
        $graphics = [Drawing.Graphics]::FromImage($bitmap)
        try {
            $graphics.CopyFromScreen([int]$bounds.Left, [int]$bounds.Top, 0, 0, $bitmap.Size)
        } finally { $graphics.Dispose() }
        $bitmap.Save((Join-Path $evidencePath "$Name.png"), [Drawing.Imaging.ImageFormat]::Png)
    } finally { $bitmap.Dispose() }
}

function Install-VerifiedInstaller($Package, $Receipt, [string]$LogFilename) {
    if ($MsiLocale) {
        $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
        $principal = [Security.Principal.WindowsPrincipal]::new($identity)
        if (!$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
            throw 'The per-machine MSI requires the administrator token supplied by the hosted runner.'
        }
        $setupPath = Join-Path ([Environment]::SystemDirectory) 'msiexec.exe'
        $logPath = Join-Path $evidencePath $LogFilename
        $setupArgs = '/i "{0}" /qn /norestart /Lwe "{1}"' -f $Package.path, $logPath
    } else {
        $setupPath = $Package.path
        $setupArgs = '/S'
    }
    $setup = Start-Process -FilePath $setupPath -ArgumentList $setupArgs -PassThru
    if (!$setup.WaitForExit(120000)) { $setup.Kill(); throw "The $kind installer did not finish." }
    $Receipt.installer_exit_code = $setup.ExitCode
    if ($setup.ExitCode -ne 0) {
        throw "The $kind installer exited with code $($setup.ExitCode)."
    }
    if (!(Test-Path -LiteralPath $app -PathType Leaf)) {
        throw "The verified $kind installer did not create the desktop app at $app."
    }
}

function Start-VerifiedDesktop([string]$Config, [string]$Revision) {
    $start = New-Object Diagnostics.ProcessStartInfo
    $start.FileName = $app
    $start.Arguments = '"' + $Config + '"'
    $start.WorkingDirectory = $project
    $start.UseShellExecute = $false
    $start.EnvironmentVariables['LIXITY_LANG'] = 'en'
    $start.EnvironmentVariables['WEBVIEW2_USER_DATA_FOLDER'] = (Join-Path $project 'WebView2')
    $script:appProcess = [Diagnostics.Process]::Start($start)
    $null = Wait-For 'the synthetic project window' { Project-Window } -Seconds 45
    $desktop = New-Object -ComObject WScript.Shell
    $null = $desktop.AppActivate($appProcess.Id)
    $null = Wait-For 'the synthetic project foreground' { Current-WindowIsForeground }

    $log = Join-Path $env:LOCALAPPDATA 'lixity\service\desktop-sidecar.log'
    $entryPattern = "event=desktop_engine_ready host_pid=$($appProcess.Id) engine_pid=(\d+) .*source_revision=$Revision\b"
    $ready = Wait-For 'the installed engine and source commit' {
        if (Test-Path -LiteralPath $log) {
            Get-Content -LiteralPath $log -Tail 30 | Select-String -Pattern $entryPattern | Select-Object -Last 1
        }
    }
    $script:engine = Get-Process -Id ([int]$ready.Matches[0].Groups[1].Value)
    if ($engine.Path -ne $expectedPython) { throw 'The installed desktop did not use its bundled Python.' }
    $script:listener = @(Get-NetTCPConnection -State Listen -OwningProcess $engine.Id)
    if ($listener.Count -ne 1 -or $listener[0].LocalAddress -ne '127.0.0.1') {
        throw 'Expected one loopback listener for the installed engine.'
    }
    $webview = Wait-For 'the installed WebView2 renderer' {
        Get-CimInstance Win32_Process -Filter "ParentProcessId = $($appProcess.Id) AND Name = 'msedgewebview2.exe'" |
            Select-Object -First 1
    }
    return [Diagnostics.FileVersionInfo]::GetVersionInfo($webview.ExecutablePath).ProductVersion
}

function Stop-VerifiedDesktop {
    if (!$appProcess.CloseMainWindow() -or !$appProcess.WaitForExit(15000) -or $appProcess.ExitCode -ne 0) {
        throw 'The installed desktop did not exit gracefully.'
    }
    if (!$engine.WaitForExit(10000)) { throw 'The bundled Python engine did not exit with the desktop.' }
    if (@(Get-NetTCPConnection -LocalPort $listener[0].LocalPort -State Listen -ErrorAction SilentlyContinue).Count) {
        throw 'The desktop loopback listener did not close.'
    }
    $script:appProcess = $null
    $script:engine = $null
}

function Read-RetainedProject([string]$Mode) {
    $fixture = Join-Path $PSScriptRoot 'smoke_desktop_project_transition.py'
    $fixtureArguments = @()
    if ($upgrade) { $fixtureArguments += '--shared-project' }
    $response = & $expectedPython -I -B $fixture @fixtureArguments $Mode $project
    if ($LASTEXITCODE -ne 0) { throw "The installed project retention $Mode failed." }
    $receipt = $response | ConvertFrom-Json
    if (!$receipt.ok -or $receipt.phase -cne $Mode -or $receipt.changed -ne ($Mode -eq 'seed')) {
        throw "Unexpected project retention $Mode receipt."
    }
    return $receipt
}

function Test-ProjectTransition {
    $script:windowTitle = "Lixity Synthetic Harbour $([char]0x2014) Lixity"
    $config = Join-Path $project 'lixity.toml'
    $witness = 'Mara left the lantern on the sill. The door clicked.'
    $result.transition_kind = if ($upgrade) { 'installer version upgrade' } else { 'same-version installer replacement and revert' }
    $result.installer_method = if ($MsiLocale) { 'msiexec /i /qn /norestart' } else { 'NSIS /S' }
    $result.transitions = @()
    $expectedState = $null
    $referenceExecutable = $null
    $legs = @(
        @{ name = 'baseline'; package = $baselineInstaller; revision = $BaselineRevision },
        @{ name = 'replacement'; package = $candidate; revision = $ExpectedRevision }
    )
    if (!$upgrade) { $legs += @{ name = 'revert'; package = $baselineInstaller; revision = $BaselineRevision } }
    foreach ($leg in $legs) {
        $name = $leg.name
        $receipt = [ordered]@{
            phase = $name
            revision = $leg.revision
            installer = $leg.package.filename
            installer_bytes = $leg.package.bytes
            installer_version = $leg.package.version
            sha256 = $leg.package.sha256
        }
        $result.transitions += $receipt
        $result.stage = "$name installer"
        Install-VerifiedInstaller $leg.package $receipt "$name-msi-install.log"
        $receipt.installed_executable_sha256 = (Get-FileHash -LiteralPath $app -Algorithm SHA256).Hash.ToLowerInvariant()
        $receipt.installed_product_version = [Diagnostics.FileVersionInfo]::GetVersionInfo($app).ProductVersion
        if ($receipt.installed_product_version -cne $leg.package.version) {
            throw "Unexpected installed product version after $name."
        }
        if ($name -eq 'baseline') {
            $referenceExecutable = $receipt.installed_executable_sha256
            $result.stage = 'seed retained project'
            $seed = Read-RetainedProject 'seed'
            $expectedState = $seed.state | ConvertTo-Json -Depth 20 -Compress
        } elseif ($name -eq 'revert' -and $referenceExecutable -cne $receipt.installed_executable_sha256) {
            throw 'The restored executable does not match the baseline.'
        }

        $result.stage = "$name native readback"
        $receipt.webview = Start-VerifiedDesktop $config $leg.revision
        Invoke-Control 'manuscript-write' 'Write'
        $edit = Wait-For 'the retained manuscript editor' { Find-Control -Name 'Manuscript' -Action -Editor }
        $null = Wait-For 'the exact retained manuscript passage' {
            (Editor-TextPattern $edit).DocumentRange.GetText(-1).Contains($witness)
        }
        $receipt.retained_passage_read_in_webview = $true
        Save-WindowCapture "$name-retained-manuscript"
        Invoke-Control 'manuscript-close' 'Close writing'
        Stop-VerifiedDesktop

        $result.stage = "$name retained project readback"
        $verified = Read-RetainedProject 'verify'
        if ($verified.runtime.lixity_version -cne $leg.package.version) {
            throw "Unexpected bundled engine version after $name."
        }
        if (($verified.state | ConvertTo-Json -Depth 20 -Compress) -cne $expectedState) {
            throw "The verified project state changed after $name."
        }
        $receipt.runtime = $verified.runtime
        $receipt.project_state = $verified.state
    }
}

try {
    Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, WindowsBase, System.Windows.Forms, System.Drawing
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class LixityTestWindows {
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
}
'@
    if ($baselineInstaller) {
        Test-ProjectTransition
        $result.stage = 'complete'
        $result.result = 'passed'
        Write-Host "Installed Windows $($result.transition_kind) preserved the synthetic project."
        return
    }

    Install-VerifiedInstaller $candidate $result 'msi-install.log'
    $result.stage = 'native startup'
    $config = Join-Path $project 'lixity.toml'
    $source = Join-Path $project 'book.md'
    [IO.File]::WriteAllText($config, "language = `"en`"`ntitle = `"$title`"`nmanuscript = `"book.md`"`n")
    [IO.File]::WriteAllText($source, $baseline)
    $result.webview = Start-VerifiedDesktop $config $ExpectedRevision

    $result.stage = 'open rhythm evidence'
    Invoke-Control 'workbench-overview-open' 'Analysis overview'
    Invoke-Control -Name 'Explore patterns'
    Invoke-Control -Name 'Sentence rhythm'
    Invoke-Control -Name 'Rhythm' -Expand
    $dot = [char]0x00b7
    Invoke-Control -Name "2 $dot Departure $dot " -MatchPrefix
    Invoke-Control -Name "Show in manuscript $dot Closing $dot Chapters 2 $dot " -MatchPrefix
    $null = Wait-For 'the closing evidence toolbar' {
        $toolbar = Find-Control -Id 'motif-selection-bar'
        $toolbar -and $toolbar.Current.Name.StartsWith("Closing $dot ")
    }
    Save-WindowCapture 'closing-evidence'

    $result.stage = 'editor keyboard and selection'
    Invoke-Control 'manuscript-write' 'Write'
    $edit = Wait-For 'the manuscript editor' { Find-Control -Name 'Manuscript' -Action -Editor }
    $edit.SetFocus()
    Send-Focused $edit '{HOME}'
    Send-Focused $edit '^b'
    $text = Editor-TextPattern $edit
    if ($text.DocumentRange.GetText(-1).Contains('**')) { throw 'Bold at a plain caret inserted a placeholder.' }
    Send-Focused $edit '+{END}'
    $null = Wait-For 'the exact closing sentence selection' {
        $selection = @((Editor-TextPattern $edit).GetSelection())
        $selection.Count -eq 1 -and $selection[0].GetText(-1) -ceq $closing
    }
    Save-WindowCapture 'editor-selection'
    Send-Focused $edit '^b'
    $null = Wait-For 'the bold delimiters' { (Editor-TextPattern $edit).DocumentRange.GetText(-1).Contains("**$closing**") }
    Send-Focused $edit '^z'
    $null = Wait-For 'the original text after Undo' { !(Editor-TextPattern $edit).DocumentRange.GetText(-1).Contains('**') }
    Send-Focused $edit '{HOME}'
    Send-Focused $edit $added
    Send-Focused $edit '{ENTER}{ENTER}'

    $result.stage = 'save and return from writing'
    Invoke-Control 'manuscript-close' 'Close writing'
    $null = Wait-For 'the exact saved manuscript' {
        [Convert]::ToBase64String([IO.File]::ReadAllBytes($source)) -ceq $expectedBytes
    }
    $dash = [char]0x2013
    $null = Wait-For 'paragraph details at relocated line 13' {
        Find-Control -Name "2. Departure $dot Manuscript $dot lines 13${dash}13"
    }
    Save-WindowCapture 'saved-passage-return'
    $result.stage = 'graceful exit'
    Stop-VerifiedDesktop
    $result.stage = 'complete'
    $result.result = 'passed'
} catch {
    $result.failure = $_.Exception.Message
    if ($appProcess -and !$appProcess.HasExited) {
        try { Save-WindowCapture 'failure' } catch { Write-Warning 'The failure screenshot could not be captured.' }
        $result.windowTitle = $appProcess.MainWindowTitle
        $window = Project-Window
        if ($window) {
            $nodes = $window.FindAll([System.Windows.Automation.TreeScope]::Descendants,
                [System.Windows.Automation.Condition]::TrueCondition)
            $result.controls = @($nodes | Select-Object -First 80 | ForEach-Object {
                try {
                    if ($_.Current.Name -or $_.Current.AutomationId) {
                        [ordered]@{ name = $_.Current.Name; id = $_.Current.AutomationId; role = $_.Current.ControlType.ProgrammaticName }
                    }
                } catch [System.Windows.Automation.ElementNotAvailableException] {}
            })
        }
    }
    throw
} finally {
    if ($appProcess -and !$appProcess.HasExited) {
        $null = $appProcess.CloseMainWindow()
        if (!$appProcess.WaitForExit(3000)) { $appProcess.Kill(); $appProcess.WaitForExit() }
    }
    Write-Evidence 'result.json' $result
    # WebView2 can briefly retain profile locks after the desktop process exits.
    for ($attempt = 0; $attempt -lt 10; $attempt++) {
        try {
            Remove-Item -LiteralPath $project -Recurse -Force
            break
        } catch {
            if ($attempt -eq 9) { Write-Warning 'The disposable runner still holds the synthetic project open.' }
            else { Start-Sleep -Milliseconds 300 }
        }
    }
}

Write-Host 'Installed Windows WebView2 writing journey passed.'
