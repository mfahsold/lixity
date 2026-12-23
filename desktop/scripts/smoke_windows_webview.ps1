# Verify an NSIS or localized MSI candidate in the installed Windows WebView.
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$InstallerDirectory,
    [Parameter(Mandatory = $true)][ValidatePattern('^[0-9a-f]{40}$')][string]$ExpectedRevision,
    [Parameter(Mandatory = $true)][string]$EvidenceDirectory,
    [ValidateSet('de-DE', 'en-US', IgnoreCase = $false)][string]$MsiLocale,
    [string]$BaselineInstallerDirectory,
    [ValidatePattern('^[0-9a-f]{40}$')][string]$BaselineRevision,
    [switch]$DossierConfirmation,
    [switch]$LiteraryReview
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
if (($DossierConfirmation -and ($BaselineInstallerDirectory -or $LiteraryReview)) -or
    ($LiteraryReview -and $BaselineInstallerDirectory)) {
    throw 'Select only one of dossier confirmation, literary review, or an installer transition.'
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

function Find-Control([string]$Id = '', [string]$Name = '', [switch]$Action, [switch]$MatchPrefix, [switch]$Editor,
    $Container, [switch]$Button, [switch]$Dialog, [switch]$ComboBox) {
    $window = Project-Window
    if (!$window) { return }
    if ($Container) { $window = $Container }
    $nodes = $window.FindAll([System.Windows.Automation.TreeScope]::Descendants,
        [System.Windows.Automation.Condition]::TrueCondition)
    $named = @()
    foreach ($node in $nodes) {
        try {
            $current = $node.Current
            if ($Action -and (!$current.IsEnabled -or !$current.IsKeyboardFocusable)) { continue }
            if ($Button -and $current.ControlType -ne [System.Windows.Automation.ControlType]::Button) { continue }
            if ($ComboBox -and $current.ControlType -ne [System.Windows.Automation.ControlType]::ComboBox) { continue }
            if ($Dialog -and $current.AutomationId -cne 'action-confirmation' -and
                $current.LocalizedControlType -cne 'dialog' -and
                $current.ControlType -ne [System.Windows.Automation.ControlType]::Window) {
                continue
            }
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

function Invoke-Control([string]$Id = '', [string]$Name = '', [switch]$MatchPrefix, [switch]$Expand,
    $Container, [switch]$Button, [string]$ContainerId = '') {
    $node = Wait-For "$Id $Name" {
        if ($ContainerId) {
            $Container = Find-Control -Id $ContainerId
            if (!$Container) { return }
        }
        $target = Find-Control $Id $Name -Action:(!$Button) -MatchPrefix:$MatchPrefix `
            -Container $Container -Button:$Button
        if ($target -and $target.Current.IsEnabled) { return $target }
    }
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

function Read-DossierState([string]$Phase) {
    $probe = Join-Path $PSScriptRoot 'smoke_linux_webview.py'
    $response = & $expectedPython -I -B $probe 'dossier-state' $project
    if ($LASTEXITCODE -ne 0) { throw "The installed dossier readback failed at $Phase." }
    $observed = $response | ConvertFrom-Json
    Write-Evidence "dossier-$Phase.json" $observed
    return $observed
}

function Assert-UnchangedDossier($Before, [string]$Phase) {
    $observed = Read-DossierState $Phase
    if (($observed | ConvertTo-Json -Depth 20 -Compress) -cne ($Before | ConvertTo-Json -Depth 20 -Compress)) {
        throw "The synthetic dossier state changed at $Phase."
    }
}

function Find-VisibleDossierPane([string]$Id) {
    $pane = Find-Control -Id $Id
    if ($pane -and !$pane.Current.IsOffscreen) { return $pane }
}

function Open-DossierPane([string]$TabId, [string]$PaneId) {
    $pane = Find-VisibleDossierPane $PaneId
    if ($pane) { return $pane }
    $tab = Wait-For "the $TabId tab" { Find-Control -Id $TabId -Action }
    $null = Wait-For 'the verified dossier window foreground' { Current-WindowIsForeground }
    $invoke = $null
    $select = $null
    if ($tab.TryGetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern, [ref]$invoke)) {
        $invoke.Invoke()
    } elseif ($tab.TryGetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern, [ref]$select)) {
        $select.Select()
    } else {
        $tab.SetFocus()
        $target = Wait-For "the $PaneId pane or confirmed tab focus" {
            $active = Find-VisibleDossierPane $PaneId
            if ($active) { return $active }
            $current = Find-Control -Id $TabId -Action
            if ($current -and (Current-WindowIsForeground) -and [System.Windows.Automation.Automation]::Compare(
                $current, [System.Windows.Automation.AutomationElement]::FocusedElement)) { return $current }
        }
        if ($target.Current.AutomationId -ceq $PaneId) { return $target }
        Send-Focused $target '{ENTER}'
    }
    return Wait-For "the visible $PaneId pane" { Find-VisibleDossierPane $PaneId }
}

function Open-DossierCatalogue {
    $null = Open-DossierPane 'tab-view-research' 'view-pane-research'
    # Research normally opens the dossier catalogue directly.
    return Open-DossierPane 'research-tab-dossiers' 'rtab-dossiers'
}

function Press-DossierControl($Control) {
    $null = Wait-For 'the verified dossier window foreground' { Current-WindowIsForeground }
    $Control.SetFocus()
    $null = Wait-For 'the verified dossier button focus' {
        (Current-WindowIsForeground) -and [System.Windows.Automation.Automation]::Compare(
            $Control, [System.Windows.Automation.AutomationElement]::FocusedElement)
    }
    Send-Focused $Control '{ENTER}'
}

function Open-DossierConfirmation([string]$Action, [string]$Question) {
    $trigger = Wait-For 'the dossier withdrawal button' { Find-Control -Name $Action -Action -Button }
    Press-DossierControl $trigger
    return Wait-For 'the dossier confirmation dialog' { Find-Control -Name $Question -Dialog }
}

function Test-DossierConfirmation {
    $config = Join-Path $project 'lixity.toml'
    $withdraw = 'Withdraw dossier'
    $result.journey = 'dossier confirmation'
    $result.stage = 'seed dossier and linked evidence'
    $seed = Read-RetainedProject 'seed'
    $script:windowTitle = "$($seed.state.title) $([char]0x2014) Lixity"
    Write-Evidence 'dossier-seed.json' $seed
    if ($seed.runtime.bundle_target -cne $target -or $seed.runtime.lixity_version -cne $candidate.version) {
        throw 'Unexpected installed runtime for the synthetic dossier.'
    }
    $before = Read-DossierState 'before'
    $id = $seed.state.dossier_id
    if (!$before.audit_ok -or $before.history.title -cne 'Harbour notes' -or $before.history.availability -cne 'active' -or
        $before.history.revision -ne $seed.state.dossier_revision -or @($before.active_ids).Count -ne 1 -or
        $before.active_ids[0] -cne $id -or @($before.tombstones).Count -ne 0 -or
        $before.evidence.link_id -cne $seed.state.evidence_link_id -or $before.evidence.anchor_state -cne 'resolved') {
        throw 'The seed must contain one active dossier with resolved manuscript evidence.'
    }
    $title = $before.history.title
    $question = "Withdraw $([char]0x201c)$title$([char]0x201d) from the active list? Its saved revisions, citations, and links remain in the archive."
    $result.stage = 'open dossier in the installed WebView'
    $result.webview = Start-VerifiedDesktop $config $ExpectedRevision
    $catalogue = Open-DossierCatalogue
    $result.stage = 'open the seeded dossier entry'
    $null = Wait-For 'the exact synthetic dossier card' { Find-Control -Name $title -Container $catalogue }
    $entry = Wait-For 'the seeded dossier entry button' {
        Find-Control -Name 'View entry' -Action -Button -Container $catalogue
    }
    Press-DossierControl $entry

    foreach ($phase in @('cancel', 'confirm')) {
        $result.stage = "$phase dossier withdrawal"
        $dialog = Open-DossierConfirmation $withdraw $question
        $cancel = Wait-For 'the focused Cancel button inside the confirmation' {
            $control = Find-Control -Name 'Cancel' -Container $dialog -Action -Button
            if ($control -and [System.Windows.Automation.Automation]::Compare(
                $control, [System.Windows.Automation.AutomationElement]::FocusedElement)) { $control }
        }
        Assert-UnchangedDossier $before "$phase-held"
        Save-WindowCapture "dossier-$phase-prompt"
        if ($phase -eq 'cancel') {
            Send-Focused $cancel '{ENTER}'
            $null = Wait-For 'focus returned to the dossier withdrawal button' {
                $control = Find-Control -Name $withdraw -Action -Button
                $control -and !(Find-Control -Name $question -Dialog) -and
                    [System.Windows.Automation.Automation]::Compare(
                        $control, [System.Windows.Automation.AutomationElement]::FocusedElement)
            }
            Assert-UnchangedDossier $before 'cancelled'
        } else {
            $confirm = Wait-For 'Withdraw dossier inside the confirmation' {
                Find-Control -Name $withdraw -Container $dialog -Action -Button
            }
            Press-DossierControl $confirm
        }
    }

    $result.stage = 'verify exact withdrawal and retained history'
    $empty = 'No dossiers yet.'
    $null = Wait-For 'the empty active dossier catalogue' { Find-Control -Name $empty }
    $after = Read-DossierState 'confirmed'
    $head = 'research/HEAD.json'
    $tombstones = @($after.tombstones)
    if (!$after.audit_ok -or $after.snapshot -ceq $before.snapshot -or $after.archive.$head -ceq $before.archive.$head -or
        @($after.active_ids).Count -ne 0 -or $tombstones.Count -ne 1 -or $tombstones[0].id -cne $id -or
        $tombstones[0].revision -ne $before.history.revision -or $tombstones[0].kind -cne 'dossier' -or
        $tombstones[0].operation -cne 'withdraw' -or $after.history.availability -cne 'withdrawn' -or
        $after.history.title -cne $title -or $after.history.body -cne $before.history.body -or
        $after.history.revision -ne $before.history.revision) {
        throw 'The confirmation did not withdraw exactly the selected dossier and retain its revision.'
    }
    foreach ($field in @('protected', 'evidence', 'records')) {
        if ((ConvertTo-Json -InputObject $after.$field -Depth 20 -Compress) -cne
            (ConvertTo-Json -InputObject $before.$field -Depth 20 -Compress)) {
            throw "Confirmed withdrawal changed protected dossier data ($field)."
        }
    }
    foreach ($record in $before.archive.PSObject.Properties) {
        $retained = $after.archive.PSObject.Properties[$record.Name]
        if ($record.Name -cne $head -and (!$retained -or $retained.Value -cne $record.Value)) {
            throw "Confirmed withdrawal changed an existing archive object ($($record.Name))."
        }
    }
    Save-WindowCapture 'dossier-withdrawn'
    Stop-VerifiedDesktop

    $result.stage = 'reopen withdrawn dossier project'
    $result.reopened_webview = Start-VerifiedDesktop $config $ExpectedRevision
    $catalogue = Open-DossierCatalogue
    $null = Wait-For 'persisted active catalogue after reopening' { Find-Control -Name $empty -Container $catalogue }
    Assert-UnchangedDossier $after 'reopened'
    Stop-VerifiedDesktop
    $result.dossier_id = $id
    $result.dossier_cancel_preserved_project = $true
    $result.dossier_withdrawal_preserved_history_and_evidence = $true
    $result.dossier_reopen_verified = $true
}

function Read-LiteraryState([string]$Phase) {
    $probe = Join-Path $PSScriptRoot 'smoke_desktop_literary_review.py'
    $response = & $expectedPython -I -B $probe $Phase $project
    if ($LASTEXITCODE -ne 0) { throw "The installed literary review fixture failed at $Phase." }
    $state = $response | ConvertFrom-Json
    if (!$state.ok -or $state.phase -cne $Phase -or $state.runtime.bundle_target -cne $target -or
        $state.runtime.lixity_version -cne $candidate.version) {
        throw "Unexpected bundled runtime or literary review receipt at $Phase."
    }
    Write-Evidence "literary-$Phase.json" $state
    return $state
}

function Open-LiterarySection([string]$Id, [string]$Workflow, [string]$Section, [string]$Disclosure) {
    $navigation = Wait-For 'the installed reader or analysis overview' {
        $overview = Find-Control -Id 'workbench-overview-back' -Action
        if ($overview) { return $overview }
        Find-Control -Id 'workbench-overview-open' -Action
    }
    if ($navigation.Current.AutomationId -ceq 'workbench-overview-open') {
        Invoke-Control 'workbench-overview-open' 'Analysis overview'
    }
    Invoke-Control -Name $Workflow -ContainerId 'analysis-workflows' -Button
    Invoke-Control -Name $Section -ContainerId 'analysis-workflow-sections' -Button
    Invoke-Control -Name $Disclosure -ContainerId "trace-$Id" -Button -Expand
    return Wait-For "the $Disclosure disclosure in WebView2" { Find-Control -Id "trace-$Id" }
}

function Focus-LiteraryControl([string]$Name, $Pane, [switch]$ComboBox) {
    return Wait-For "verified focus on $Name in the literary review" {
        if (!(Current-WindowIsForeground)) { return }
        $node = Find-Control -Name $Name -Action -Container $Pane -ComboBox:$ComboBox
        if (!$node) { return }
        $focused = [System.Windows.Automation.AutomationElement]::FocusedElement
        if (!$focused -or ![System.Windows.Automation.Automation]::Compare($node, $focused)) {
            try { $node.SetFocus() }
            catch [System.Management.Automation.MethodInvocationException] { return }
            # The WebView2 provider can publish the focused node after SetFocus returns.
            $focused = [System.Windows.Automation.AutomationElement]::FocusedElement
        }
        if ($focused -and [System.Windows.Automation.Automation]::Compare($node, $focused)) { return $node }
    }
}

function Filter-LiteraryTraces($Pane, [string]$Query) {
    $filter = Focus-LiteraryControl 'Filter traces' $Pane
    Send-Focused $filter ('^a' + $Query)
}

function Get-LiterarySelection($Control) {
    $pattern = $null
    if ($Control.TryGetCurrentPattern([System.Windows.Automation.SelectionPattern]::Pattern, [ref]$pattern)) {
        $selected = @($pattern.Current.GetSelection())
        if ($selected.Count -eq 1) { return $selected[0].Current.Name }
    }
    $pattern = $null
    if ($Control.TryGetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern, [ref]$pattern)) {
        return $pattern.Current.Value
    }
}

function Select-LiteraryOption($Pane, [string]$Name, [string]$Option, [string]$Keys) {
    $control = Wait-For "the $Name selector" { Find-Control -Name $Name -Action -Container $Pane -ComboBox }
    if ((Get-LiterarySelection $control) -cne $Option) {
        $control = Focus-LiteraryControl $Name $Pane -ComboBox
        if ((Get-LiterarySelection $control) -cne $Option) { Send-Focused $control $Keys }
    }
    $null = Wait-For "the selected option $Option" {
        $current = Find-Control -Name $Name -Action -Container $Pane -ComboBox
        $current -and (Get-LiterarySelection $current) -ceq $Option
    }
}

function Test-LiteraryText($Pane, [string]$Text, [switch]$Visible) {
    $condition = [System.Windows.Automation.PropertyCondition]::new(
        [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
        [System.Windows.Automation.ControlType]::Text)
    $parts = @($Pane.FindAll([System.Windows.Automation.TreeScope]::Descendants, $condition) |
        ForEach-Object {
            try {
                $current = $_.Current
                if (!$Visible -or !$current.IsOffscreen) { $current.Name }
            } catch [System.Windows.Automation.ElementNotAvailableException] {}
        })
    $rendered = ($parts -join ' ') -replace '\s+', ' ' -replace '\s+([.,!?])', '$1'
    return $rendered.Contains($Text)
}

function Find-LiteraryCard($Pane, [string]$PassageButton, [string]$ControlName) {
    $jump = Find-Control -Name $PassageButton -MatchPrefix -Action -Container $Pane
    if (!$jump) { return }
    $walker = [System.Windows.Automation.TreeWalker]::ControlViewWalker
    $ancestor = $walker.GetParent($jump)
    for ($depth = 0; $depth -lt 8 -and $ancestor; $depth++) {
        if ([System.Windows.Automation.Automation]::Compare($ancestor, $Pane)) { return }
        if (Find-Control -Name $ControlName -Action -Container $ancestor) { return $ancestor }
        $ancestor = $walker.GetParent($ancestor)
    }
}

function Save-LiteraryDecision($Pane, [string]$PassageButton, [string]$Status, [string]$Keys) {
    $card = Wait-For 'the identified open motif reading' { Find-LiteraryCard $Pane $PassageButton 'Open' }
    Invoke-Control -Name 'Open' -Expand -Container $card
    Select-LiteraryOption $card 'Review status' $Status $Keys
    Invoke-Control -Name 'Save decision' -Container $card
    $null = Wait-For "the persisted $Status motif reading" { Find-Control -Name $Status -Action -Container $card }
    return $card
}

function Read-LiteraryPassage($Container, [string]$Trigger, [string]$ToolbarText, [string]$PassageId,
    [string]$Passage, [string]$Capture, [switch]$StayInManuscript) {
    Invoke-Control -Name $Trigger -Container $Container
    $toolbar = Wait-For 'the exact literary evidence toolbar' {
        $bar = Find-Control -Id 'motif-selection-bar'
        if ($bar -and $bar.Current.Name.StartsWith($ToolbarText)) { return $bar }
    }
    $null = Wait-For 'the literary passage in the settled reader' {
        $paragraph = Find-Control -Id $PassageId
        $paragraph -and (Test-LiteraryText $paragraph $Passage -Visible)
    }
    Save-WindowCapture $Capture
    Invoke-Control -Name 'Close' -Container $toolbar
    $null = Wait-For 'the manuscript passage or origin after closing the evidence toolbar' {
        $bar = Find-Control -Id 'motif-selection-bar'
        if (!(Current-WindowIsForeground) -or ($bar -and !$bar.Current.IsOffscreen)) { return }
        if ($StayInManuscript) {
            $paragraph = Find-Control -Id $PassageId
            return (Find-Control -Id 'workbench-overview-open') -and $paragraph -and
                (Test-LiteraryText $paragraph $Passage -Visible)
        }
        $focused = [System.Windows.Automation.AutomationElement]::FocusedElement
        if (!$focused) { return }
        $current = $focused.Current
        $current.ControlType -eq [System.Windows.Automation.ControlType]::Button -and
            $current.Name -ceq $Trigger -and !$current.IsOffscreen
    }
    Save-WindowCapture "$Capture-restored"
}

function Test-LiteraryReview {
    $result.journey = 'literary review'
    $result.stage = 'seed literary review project'
    $seed = Read-LiteraryState 'seed'
    $closingHit = $seed.state.motif[1]
    $closingChapter = $closingHit.chapter
    $closingIndex = $closingHit.hit[0]
    $script:windowTitle = "The Harbour Light $([char]0x2014) Lixity"
    $config = Join-Path $project 'lixity.toml'
    $dot = [char]0x00b7
    $ellipsis = [char]0x2026
    $arrow = [char]0x2192
    $paragraph = [char]0x00b6
    $early = 'The beacon threw a white circle across the wet stone.'
    $closing = 'The beacon burned low while Mara counted the boats home.'
    $earlyButton = "Show in manuscript $dot beacon $dot Chapters 1 $dot $paragraph 1"
    $closingButton = "Show in manuscript $dot beacon $dot Chapters $closingChapter $dot $paragraph $($closingIndex + 1)"

    $result.stage = 'open phrase patterns in the installed WebView'
    $result.webview = Start-VerifiedDesktop $config $ExpectedRevision
    $firstPid = $appProcess.Id
    $patterns = Open-LiterarySection 'patterns' 'Explore patterns' 'Motifs & repetition' 'Phrase patterns'
    Filter-LiteraryTraces $patterns 'ropes'
    $null = Wait-For 'the two variable phrase examples' {
        (Find-Control -Name "Show in manuscript $dot harbour $ellipsis ropes $dot Chapters 1 $dot $paragraph 2" `
            -Action -Container $patterns) -and
            (Test-LiteraryText $patterns 'harbour kept ropes') -and
            (Test-LiteraryText $patterns 'harbour kept three spare ropes')
    }
    Save-WindowCapture 'literary-patterns'
    Filter-LiteraryTraces $patterns 'salt dried'
    $null = Wait-For 'the adjacent repeated phrase' {
        (Find-Control -Name "Show in manuscript $dot salt dried $dot Chapters 1 $dot $paragraph 2" `
            -Action -Container $patterns) -and
            (Test-LiteraryText $patterns 'Salt dried on the landing') -and
            (Test-LiteraryText $patterns 'Salt dried on her sleeves')
    }

    $result.stage = 'compare the closing echo in the installed WebView'
    $ending = Open-LiterarySection 'ending' 'Explore patterns' 'Scenes & style registers' 'Ending echoes'
    $null = Wait-For 'the early and closing beacon passages beside each other' {
        (Test-LiteraryText $ending $early) -and (Test-LiteraryText $ending $closing)
    }
    Read-LiteraryPassage $ending $closingButton "beacon $dot 2 / 2" "p-$closingIndex" $closing 'literary-ending'

    $result.stage = 'save planned motif readings and the dossier observation'
    $motifs = Open-LiterarySection 'motifs' 'Explore patterns' 'Motifs & repetition' 'Motifs'
    $null = Wait-For 'the nearby-word context of both beacon passages' {
        (Test-LiteraryText $motifs 'Nearby words') -and
        (Test-LiteraryText $motifs 'white') -and (Test-LiteraryText $motifs 'counted') -and
        (Test-LiteraryText $motifs $early) -and (Test-LiteraryText $motifs $closing)
    }
    $earlyCard = Save-LiteraryDecision $motifs $earlyButton 'Keep intentionally' '{END}'
    $null = Save-LiteraryDecision $motifs $closingButton 'Reviewed' '{HOME}{DOWN}'
    $null = Wait-For 'the updated progress for both readings' {
        (Test-LiteraryText $motifs 'Keep intentionally 1') -and (Test-LiteraryText $motifs 'Reviewed 1')
    }
    Invoke-Control -Name 'Add to dossier' -Container $earlyCard
    Select-LiteraryOption $earlyCard 'Dossier' 'Harbour notes' '{HOME}'
    Invoke-Control -Name 'Add to dossier' -Container $earlyCard
    Invoke-Control -Name 'Edit dossier text'
    $null = Wait-For 'the exact observation in the staged dossier body' {
        $field = Find-Control -Id 'research-revision-field-body'
        if ($field) {
            $value = $null
            $field.TryGetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern, [ref]$value) -and
                $value.Current.Value.Contains('Keep intentionally') -and $value.Current.Value.Contains('Lixity/2')
        }
    }
    Invoke-Control 'research-revision-save' 'Save dossier version'
    $null = Wait-For 'the saved literary dossier draft to close' { !(Find-Control -Id 'research-revision-field-body') }
    $result.stage = 'verify saved readings and exact dossier observation'
    $null = Read-LiteraryState 'after-review'

    $result.stage = 'return from the saved dossier to its original manuscript passage'
    Invoke-Control -Name 'Dossier' -ContainerId 'trace-motifs' -Button
    $dossier = Wait-For 'the saved observation in the linked dossier' {
        $panel = Find-Control -Id 'workspace-reader-panel'
        if ($panel -and (Test-LiteraryText $panel 'Keep intentionally')) { return $panel }
    }
    Save-WindowCapture 'literary-dossier-saved'
    $dossierButton = "Show in manuscript $dot $paragraph 1"
    Read-LiteraryPassage $dossier $dossierButton "beacon $dot 1 / 1" 'p-0' $early `
        'literary-dossier-return' -StayInManuscript

    $result.stage = 'compare a split scene and open its second source witness'
    $versions = Open-LiterarySection 'revisions' 'Compare chapters' 'Chapter matrix' 'Revisions'
    $null = Wait-For 'the seeded Pump House chapter comparison' {
        $chapter = Find-Control -Name 'Chapter changes' -Container $versions -ComboBox
        $chapter -and ([string](Get-LiterarySelection $chapter)).StartsWith("2 $dot The Pump House $dot ")
    }
    $alignment = "Possible scene alignment $dot 1 $arrow 1 + 2"
    Select-LiteraryOption $versions 'Compare by' $alignment '{HOME}{DOWN}'
    $sceneButton = "Show in manuscript $dot $alignment $dot Chapters 2 $dot $paragraph 4"
    Read-LiteraryPassage $versions $sceneButton "$alignment $dot 2 / 2" 'p-3' `
        'The tally board rattled against the blue door.' 'literary-scene-return'
    $null = Wait-For 'the retained scene alignment after returning' {
        $reopened = Find-Control -Id 'trace-revisions'
        if (!$reopened) { return }
        $scope = Find-Control -Name 'Compare by' -Action -Container $reopened -ComboBox
        $scope -and (Get-LiterarySelection $scope) -ceq $alignment
    }
    Stop-VerifiedDesktop

    $result.stage = 'revise the synthetic manuscript'
    $null = Read-LiteraryState 'revise'
    $result.reopened_webview = Start-VerifiedDesktop $config $ExpectedRevision
    if ($appProcess.Id -eq $firstPid) { throw 'Expected a separate native process after revision.' }
    $result.stage = 'read both retained decisions after the controlled manuscript revision'
    $queue = Open-LiterarySection 'queue' 'Review passages' 'Tense findings' 'Saved reading decisions'
    $null = Wait-For 'the changed early reading and unchanged closing reading' {
        (Test-LiteraryText $queue 'Passage or context may have changed') -and
        (Test-LiteraryText $queue 'Reviewed') -and (Test-LiteraryText $queue $closing)
    }
    Save-WindowCapture 'literary-review-reopened'
    Stop-VerifiedDesktop
    $null = Read-LiteraryState 'final'
    $result.native_literary_review = $true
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
    if ($DossierConfirmation) {
        Test-DossierConfirmation
        $result.stage = 'complete'
        $result.result = 'passed'
        Write-Host 'Installed Windows WebView2 dossier confirmation preserved the historical dossier and linked evidence.'
        return
    }
    if ($LiteraryReview) {
        Test-LiteraryReview
        $result.stage = 'complete'
        $result.result = 'passed'
        Write-Host 'Installed Windows WebView2 literary review passed.'
        return
    }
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
    if ($LiteraryReview) { $result.failure_stack = $_.ScriptStackTrace }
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
                        $current = $_.Current
                        $control = [ordered]@{ name = $current.Name; id = $current.AutomationId; role = $current.ControlType.ProgrammaticName }
                        if ($LiteraryReview) {
                            $control.enabled = $current.IsEnabled
                            $control.focusable = $current.IsKeyboardFocusable
                            $control.offscreen = $current.IsOffscreen
                        }
                        $control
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
