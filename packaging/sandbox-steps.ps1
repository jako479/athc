# Runs INSIDE Windows Sandbox; release-test.ps1 maps it in and launches it via
# the sandbox LogonCommand. Installs the setup.exe silently, runs every athc
# command and subcommand on the integration-test fixtures (outputs compared
# against the goldens where the tests keep one), upgrades over the install and
# over a faked 0.1.0, checks it refuses to install over a newer version,
# uninstalls, and writes
# PASS/FAIL lines to Desktop\out (a writable mapping back to the host).

$ErrorActionPreference = 'Continue'
$desk      = 'C:\Users\WDAGUtilityAccount\Desktop'
$out       = Join-Path $desk 'out'
$results   = Join-Path $out 'results.txt'
$expected  = Join-Path $desk 'expected'
$version   = (Get-Content (Join-Path $desk 'assets\version.txt')).Trim()
$setupName = (Get-Content (Join-Path $desk 'assets\setup.txt')).Trim()
$setup     = Join-Path $desk "dist\$setupName"
$extra     = Join-Path $desk 'assets\extra-steps.ps1'
$app       = Join-Path $env:LOCALAPPDATA 'Programs\Assistant to the Head Coach'
$exe       = Join-Path $app 'athc.exe'
$cfgDir    = Join-Path $env:LOCALAPPDATA 'athc'
$leagues   = Join-Path $cfgDir 'leagues'
$menu      = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Assistant to the Head Coach'
# Writable copies of the fixtures; every command runs in $work.
$data      = 'C:\test\data'
$work      = 'C:\test\work'

Start-Transcript -Path (Join-Path $out 'transcript.log') | Out-Null
Set-Content $results "sandbox installer test v$version ($setupName) $(Get-Date -Format s)"

function Check([string]$name, [bool]$ok) {
    if ($ok) { $script:pass++ } else { $script:fail++ }
    $tag = if ($ok) { 'PASS' } else { 'FAIL' }
    Add-Content $results "$tag  $name"
}
$pass = 0; $fail = 0

# Runs athc.exe with $argv in $cwd. Each run's stdout and stderr land in
# out\cmd-NN.out.txt and .err.txt; out\commands.txt lists the runs.
$runs = 0
function Athc([string[]]$argv, [string]$cwd = $work, [switch]$ProcessOnly) {
    $script:runs++
    $base = Join-Path $out ('cmd-{0:D2}' -f $script:runs)
    $line = ($argv | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }) -join ' '
    Add-Content (Join-Path $out 'commands.txt') ('{0:D2}  athc {1}' -f $script:runs, $line)
    # -Wait also waits for every program the command starts, and the browser
    # that a standings or fpi page opens never ends: -ProcessOnly waits for athc.exe
    # alone. Reading Handle first keeps its exit code readable.
    $p = Start-Process $exe -ArgumentList $line -WorkingDirectory $cwd `
        -RedirectStandardOutput "$base.out.txt" -RedirectStandardError "$base.err.txt" `
        -NoNewWindow -Wait:(-not $ProcessOnly) -PassThru
    if ($ProcessOnly) { $null = $p.Handle; $p.WaitForExit() }
    $stdout = [IO.File]::ReadAllText("$base.out.txt")
    $stderr = [IO.File]::ReadAllText("$base.err.txt")
    [pscustomobject]@{ Code = $p.ExitCode; Out = $stdout; All = $stdout + $stderr }
}

# Text compared line by line: the goldens are stored with LF, athc writes CRLF.
function Lines([string]$text) { ($text -replace "`r`n", "`n").TrimEnd("`n") }
function Raw([string]$name) { [IO.File]::ReadAllText((Join-Path $expected $name)) -replace "`r`n", "`n" }
function Golden([string]$name) { Lines (Raw $name) }
# Full fixture paths shortened to file names, as the tests do before comparing.
function Short([string]$text, [string[]]$paths) {
    foreach ($p in $paths) { $text = $text.Replace($p, (Split-Path $p -Leaf)) }
    Lines $text
}

# --- install -----------------------------------------------------------
Start-Process $setup -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', "/LOG=$out\install1.log" -Wait
Check 'install: athc.exe present' (Test-Path $exe)
foreach ($doc in 'README.txt', 'autocontinue.txt', 'check-ppp.txt', 'config.txt',
                 'convert-pdb.txt', 'fpi.txt', 'gameplan.txt', 'generate-schedule.txt',
                 'injuries.txt', 'playpool.txt', 'profile.txt', 'scorebug.txt',
                 'standings.txt', 'CHANGELOG.txt', 'LICENSE.txt') {
    Check "install: $doc in the install folder" (Test-Path (Join-Path $app $doc))
}
foreach ($file in 'athc.toml', 'leagues\PNFL\league.toml', 'leagues\PNFL\gameplan.toml',
                  'leagues\PNFL\scheduler.toml', 'leagues\PCFL\league.toml',
                  'leagues\PCFL\scheduler.toml') {
    Check "install: $file seeded" (Test-Path (Join-Path $cfgDir $file))
}
foreach ($doc in 'README', 'autocontinue', 'check-ppp', 'config', 'convert-pdb', 'fpi', 'gameplan',
                 'generate-schedule', 'injuries', 'playpool', 'profile', 'scorebug', 'standings') {
    Check "install: start-menu shortcut $doc present" (Test-Path (Join-Path $menu "$doc.lnk"))
}
$regPath = (Get-ItemProperty 'HKCU:\Environment' -ErrorAction SilentlyContinue).Path
Check 'install: install folder on user PATH' ($regPath -like "*$app*")
$ver = ''
if (Test-Path $exe) { $ver = (& $exe --version 2>&1 | Out-String).Trim() }
Check "install: --version reports $version (got '$ver')" ($ver -match [regex]::Escape($version))
# This console predates the install; a new one reads PATH from the registry.
$env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' +
            [Environment]::GetEnvironmentVariable('Path', 'User')
$byName = (cmd /c 'athc --version' 2>&1 | Out-String).Trim()
Check "install: athc runs by name from PATH (got '$byName')" ($byName -match "^athc, version $([regex]::Escape($version))$")

# --- fixtures ------------------------------------------------------------
New-Item -ItemType Directory -Force $work | Out-Null
Copy-Item (Join-Path $desk 'data') 'C:\test' -Recurse
# The copies may carry the read-only mapping's attribute; the edits need them writable.
Get-ChildItem 'C:\test' -Recurse -File | ForEach-Object { $_.IsReadOnly = $false }
foreach ($name in 'offense.pln', 'offense2.pln', 'offense3.pln') {
    Copy-Item (Join-Path $data 'offense.pln') (Join-Path $work $name)
}
Copy-Item (Join-Path $data 'TST-OFF1.prf') $work
Set-Content (Join-Path $work 'normals.txt') 'OR45RL01'
Set-Content (Join-Path $work 'specials.txt') 'LIONKICK'

# League TEST: the seeded PNFL league.toml (its category labels are the ones
# the goldens use) with play_path at the fixture pool, plus the tests' rule
# files. Its convert-pdb settings are the seeded athc.toml's.
$testLeague = Join-Path $leagues 'TEST'
New-Item -ItemType Directory -Force $testLeague | Out-Null
(Get-Content (Join-Path $leagues 'PNFL\league.toml')) -replace '^play_path = .*', "play_path = '$data\plays'" |
    Set-Content (Join-Path $testLeague 'league.toml')
Copy-Item (Join-Path $data 'profile_rules.toml') (Join-Path $testLeague 'profile.toml')
Copy-Item (Join-Path $data 'gameplan_rules.toml') (Join-Path $testLeague 'gameplan.toml')

# Leagues divisions and conferences: the scheduler goldens' rules and the two
# league files each (previous season for the standings, upcoming for the teams),
# with the previous season's .dat beside its .lge (release-test.ps1 puts both
# .dat files in assets).
$schedules = @(
    @{ League = 'divisions'; Season = 2048; Previous = 'PNFL-2047-after-super-bowl.lge'; Upcoming = 'PNFL-2048-after-week1.lge' },
    @{ League = 'conferences'; Season = 2029; Previous = 'conferences-previous.lge'; Upcoming = 'conferences-upcoming.lge' }
)
foreach ($case in $schedules) {
    $folder = Join-Path $leagues $case.League
    New-Item -ItemType Directory -Force $folder | Out-Null
    Copy-Item (Join-Path $data "$($case.League).scheduler.toml") (Join-Path $folder 'scheduler.toml')
    $previous = Join-Path $work "$($case.League)-previous"
    $upcoming = Join-Path $work "$($case.League)-upcoming"
    New-Item -ItemType Directory -Force $previous, $upcoming | Out-Null
    Copy-Item (Join-Path $data $case.Previous) (Join-Path $previous "$($case.League).lge")
    Copy-Item (Join-Path $desk "assets\$($case.League)-previous.dat") (Join-Path $previous "$($case.League).dat")
    Copy-Item (Join-Path $data $case.Upcoming) (Join-Path $upcoming "$($case.League).lge")
}

# League injuries: the week 14 files the injuries goldens come from, named
# after the league, with Denver as the team.
$injuryFiles = 'C:\test\injuries'
New-Item -ItemType Directory -Force $injuryFiles, (Join-Path $leagues 'injuries') | Out-Null
foreach ($ext in 'lge', 'pyr') {
    Copy-Item (Join-Path $data "48PNFL14\PNFL.$ext") (Join-Path $injuryFiles "injuries.$ext")
}
Copy-Item (Join-Path $data '48PNFL14\injury.dat') $injuryFiles
Set-Content (Join-Path $leagues 'injuries\league.toml') "[league]`r`npath = '$injuryFiles'`r`nteam = 'Denver'"

# League other_league: the season-end .lge and .dat the standings and fpi goldens come
# from (release-test.ps1 puts them in assets), named after the league. The
# page shows the league's name, so it is the name its golden was written with.
$standingsFiles = 'C:\test\standings'
New-Item -ItemType Directory -Force $standingsFiles, (Join-Path $leagues 'other_league') | Out-Null
foreach ($ext in 'lge', 'dat') {
    Copy-Item (Join-Path $desk "assets\standings.$ext") (Join-Path $standingsFiles "other_league.$ext")
}
Set-Content (Join-Path $leagues 'other_league\league.toml') "[league]`r`npath = '$standingsFiles'"

# --- every command and group answers -h ----------------------------------
# generate-schedule is hidden from the list on purpose; it is called below.
$r = Athc @('--help')
$missing = @('autocontinue', 'check-ppp', 'config', 'convert-pdb', 'fpi', 'gameplan', 'injuries', 'playpool', 'profile', 'scorebug', 'standings' |
    Where-Object { $r.Out -notmatch "(?m)^\s+$([regex]::Escape($_))\s" })
Check "athc --help lists every command (missing: $($missing -join ', '))" (($r.Code -eq 0) -and ($missing.Count -eq 0))
$commands = @(
    'config', 'config edit', 'config get', 'config path', 'config reveal', 'config set',
    'gameplan', 'gameplan check', 'gameplan create', 'gameplan find-play', 'gameplan list-normals',
    'gameplan list-specials', 'gameplan replace-play', 'gameplan set-normals',
    'gameplan set-specials', 'playpool', 'playpool check',
    'profile', 'profile check', 'profile copy', 'profile diff',
    'autocontinue', 'check-ppp', 'convert-pdb', 'fpi', 'generate-schedule', 'injuries', 'scorebug',
    'standings'
)
foreach ($command in $commands) {
    $r = Athc (($command -split ' ') + '-h')
    Check "athc $command -h" (($r.Code -eq 0) -and ($r.Out -match 'Usage:'))
}

# --- config --------------------------------------------------------------
$r = Athc @('config', 'set', 'league', 'TEST')
Check 'config set league TEST' (($r.Code -eq 0) -and ($r.Out -match '^OK ') -and ($r.Out -match 'league = TEST'))
$r = Athc @('config', 'get', 'league')
Check 'config get league prints TEST' (($r.Code -eq 0) -and ($r.Out.Trim() -eq 'TEST'))
$r = Athc @('config', 'path')
Check 'config path prints athc.toml' (($r.Code -eq 0) -and ($r.Out.Trim() -eq (Join-Path $cfgDir 'athc.toml')))
$r = Athc @('config', 'edit')
Check 'config edit opens athc.toml' ($r.Code -eq 0)
$r = Athc @('config', 'reveal')
Check 'config reveal shows athc.toml' ($r.Code -eq 0)

# --- profile -------------------------------------------------------------
foreach ($name in 'TST-OFF1', 'TST-DEF1') {
    $prf = Join-Path $data "$name.prf"
    $r = Athc @('profile', 'check', $prf)
    Check "profile check $name.prf: exit 1, report matches golden" (
        ($r.Code -eq 1) -and (Short $r.Out @($prf)).StartsWith((Golden "$name.report.txt")))
}
$base = Join-Path $data 'diff_base.prf'
$modified = Join-Path $data 'diff_modified.prf'
foreach ($ext in 'txt', 'csv') {
    $report = Join-Path $work "diff.$ext"
    $r = Athc @('profile', 'diff', $base, $modified, '-o', $report)
    $text = ''
    if (Test-Path $report) { $text = Short ([IO.File]::ReadAllText($report)) @($base, $modified) }
    Check "profile diff -o .${ext}: exit 1, report matches golden" (
        ($r.Code -eq 1) -and ($text -ceq (Golden "diff_all_fields.$ext")))
}
$r = Athc @('profile', 'copy', (Join-Path $data 'TST-OFF2.prf'), (Join-Path $work 'TST-OFF1.prf'), '--stop-clock')
Check 'profile copy --stop-clock: updated' (($r.Code -eq 0) -and ($r.All -match 'updated \(stop-clock\)'))

# --- gameplan ------------------------------------------------------------
foreach ($side in 'offense', 'defense') {
    $pln = Join-Path $data "$side.pln"
    $r = Athc @('gameplan', 'check', $pln)
    Check "gameplan check ${side}.pln: exit 1, report matches golden" (
        ($r.Code -eq 1) -and (Short $r.Out @($pln)).StartsWith((Golden "$side.report.txt")))
    $r = Athc @('gameplan', 'list-specials', $pln, '-')
    Check "gameplan list-specials ${side}.pln: matches golden" (
        ($r.Code -eq 0) -and ((Lines $r.Out) -ceq (Golden "${side}_specials.txt")))
}
$sorts = @(@('offense', 'slot'), @('offense', 'name'), @('offense', 'category'),
           @('defense', 'slot'), @('defense', 'category'))
foreach ($sort in $sorts) {
    $r = Athc @('gameplan', 'list-normals', (Join-Path $data "$($sort[0]).pln"), '-', '--sort', $sort[1])
    Check "gameplan list-normals $($sort[0]).pln --sort $($sort[1]): matches golden" (
        ($r.Code -eq 0) -and ((Lines $r.Out) -ceq (Golden "$($sort[0])_normals_$($sort[1]).txt")))
}
$target = Join-Path $work 'offense.pln'
$r = Athc @('gameplan', 'find-play', 'OR45RL01', '--path', $target)
Check 'gameplan find-play: found in slot 1-1' (($r.Code -eq 0) -and ($r.Out -match "'OR45RL01' found in slot 1-1"))
$r = Athc @('gameplan', 'replace-play', 'OR45RL01', 'DN28RM01', '--path', $target)
Check 'gameplan replace-play: DN28RM01 already in the game plan, not replaced' (
    ($r.Code -eq 1) -and ($r.All -match "'DN28RM01' already in the game plan") -and ($r.All -match "'OR45RL01' not replaced, no valid replacement"))
$r = Athc @('gameplan', 'find-play', 'OR45RL01', '--path', $target)
Check 'gameplan find-play after replace-play: still in slot 1-1' (($r.Code -eq 0) -and ($r.Out -match "'OR45RL01' found in slot 1-1"))
$r = Athc @('gameplan', 'set-normals', (Join-Path $work 'offense2.pln'), (Join-Path $work 'normals.txt'))
Check 'gameplan set-normals: updated' (($r.Code -eq 0) -and ($r.All -match 'OK +.*: updated \(1 normal play\)'))
$r = Athc @('gameplan', 'set-specials', (Join-Path $work 'specials.txt'), '--path', (Join-Path $work 'offense3.pln'))
Check 'gameplan set-specials: updated' (($r.Code -eq 0) -and ($r.All -match '1 updated, 0 skipped, 0 failed'))
$created = Join-Path $work 'created.pln'
$r = Athc @('gameplan', 'create', $created, (Join-Path $work 'normals.txt'), (Join-Path $work 'specials.txt'))
Check 'gameplan create: created' (
    ($r.Code -eq 0) -and (Test-Path $created) -and ($r.All -match 'OK +.*: created \(1 normal play, 1 special play\)'))

# --- playpool, check-ppp, convert-pdb ----------------------------------------
$r = Athc @('playpool', 'check')
Check "playpool check (league play_path): 128 plays, 0 issues" (
    ($r.Code -eq 0) -and ($r.Out -match ".+: 128 plays checked, 0 issues"))
$prf = Join-Path $data 'TST-OFF1.prf'
$pln = Join-Path $data 'offense.pln'
$r = Athc @('check-ppp', $prf, $pln)
$want = Lines ((Raw 'compat_offense.report.txt') + (Raw 'offense.report.txt') +
               "`n2 files checked, 2 with violations, 0 failed`n")
Check 'check-ppp profile + gameplan: exit 1, reports match goldens' (
    ($r.Code -eq 1) -and ((Short $r.Out @($prf, $pln)) -ceq $want))
$xlsx = Join-Path $work 'pdb.xlsx'
$r = Athc @('convert-pdb', (Join-Path $data '2045-2047.pdb'), $xlsx,
            '-o', (Join-Path $data 'offense.pln'), '-d', (Join-Path $data 'defense.pln'))
Check 'convert-pdb: exit 0, workbook written' (
    ($r.Code -eq 0) -and (Test-Path $xlsx) -and ((Get-Item $xlsx).Length -gt 0))
# An .xlsm carries the macros athc keeps as package data, so this proves the
# bundle has them.
$xlsm = Join-Path $work 'pdb.xlsm'
$r = Athc @('convert-pdb', (Join-Path $data '2045-2047.pdb'), $xlsm)
$macros = $false
if (($r.Code -eq 0) -and (Test-Path $xlsm)) {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $zip = [IO.Compression.ZipFile]::OpenRead($xlsm)
    try { $macros = [bool]($zip.Entries | Where-Object { $_.FullName -eq 'xl/vbaProject.bin' }) }
    finally { $zip.Dispose() }
}
Check 'convert-pdb .xlsm: exit 0, workbook carries the macros' $macros

# --- injuries, standings, fpi --------------------------------------------------
$r = Athc @('injuries', '--league', 'injuries')
Check 'injuries: exit 0, table matches golden' (
    ($r.Code -eq 0) -and ((Lines $r.Out) -ceq (Golden 'injuries_denver.txt')))
$r = Athc @('standings', '-', '--league', 'other_league')
Check 'standings -: exit 0, standings match golden' (
    ($r.Code -eq 0) -and ((Lines $r.Out) -ceq (Golden 'standings_console.txt')))
$page = Join-Path $work 'standings.html'
$r = Athc @('standings', $page, '--league', 'other_league') -ProcessOnly
$text = ''
if (Test-Path $page) { $text = Lines ([IO.File]::ReadAllText($page)) }
Check 'standings page: exit 0, page matches golden' (
    ($r.Code -eq 0) -and ($text -ceq (Golden 'standings_season_end.html')))
$page = Join-Path $work 'fpi.html'
$r = Athc @('fpi', $page, '--league', 'other_league') -ProcessOnly
$text = ''
if (Test-Path $page) { $text = Lines ([IO.File]::ReadAllText($page)) }
Check 'fpi page: exit 0, page matches golden' (
    ($r.Code -eq 0) -and ($text -ceq (Golden 'fpi_season_end.html')))

# --- generate-schedule: a fixed seed reproduces the goldens -------------------
# The report's run-info fields vary by machine and run; blanked as the test does.
function Report([string]$html) {
    $html = Lines $html
    foreach ($label in 'CPU', 'Command line', 'Config path', 'Elapsed (s)') {
        $html = [regex]::Replace($html, '(<b>' + [regex]::Escape($label) + ':</b> ).*?(</p>)', '$1<normalized>$2')
    }
    $html
}
foreach ($case in $schedules) {
    $dir = Join-Path $work "schedule-$($case.League)"
    New-Item -ItemType Directory -Force $dir | Out-Null
    $previous = Join-Path $work "$($case.League)-previous\$($case.League).lge"
    $upcoming = Join-Path $work "$($case.League)-upcoming\$($case.League).lge"
    $r = Athc @('generate-schedule', '--league', $case.League, '--season', $case.Season,
                '--previous', $previous, '--upcoming', $upcoming, '--seed', '0') $dir
    $files = @(Get-ChildItem $dir -Filter "schedule_$($case.Season)_*")
    $txt = $files | Where-Object { $_.Extension -eq '.txt' }
    $html = $files | Where-Object { ($_.Extension -eq '.html') -and ($_.Name -notlike '*_report.html') }
    $report = $files | Where-Object { $_.Name -like '*_report.html' }
    $ok = ($r.Code -eq 0) -and ($files.Count -eq 3)
    if ($ok) {
        $ok = ((Lines ([IO.File]::ReadAllText($txt.FullName))) -ceq (Golden "schedule_$($case.Season).txt")) -and
              ((Lines ([IO.File]::ReadAllText($html.FullName))) -ceq (Golden "schedule_$($case.Season).html")) -and
              ((Report ([IO.File]::ReadAllText($report.FullName))) -ceq (Golden "schedule_$($case.Season)_report.html"))
    }
    Check "generate-schedule --league $($case.League): exit 0, three files match goldens" $ok
}

# --- autocontinue: watches the screen until stopped ----------------------------
$watch = Join-Path $out 'autocontinue'
$p = Start-Process $exe -ArgumentList 'autocontinue' -WorkingDirectory $work `
    -RedirectStandardOutput "$watch.out.txt" -RedirectStandardError "$watch.err.txt" `
    -NoNewWindow -PassThru
Start-Sleep 10
$alive = -not $p.HasExited
if ($alive) { Stop-Process -Id $p.Id -Force }
Check 'autocontinue: still watching after 10 s' $alive
# It looks for the Continue button only while the game has focus, which never
# happens here, so check the image it would load is in the bundle.
Check 'autocontinue: Continue button image bundled' (
    Test-Path (Join-Path $app '_internal\athc\autocontinue\images\continue_button.png'))

# --- scorebug: watches the windows until stopped --------------------------------
$bug = Join-Path $out 'scorebug'
$p = Start-Process $exe -ArgumentList 'scorebug' -WorkingDirectory $work `
    -RedirectStandardOutput "$bug.out.txt" -RedirectStandardError "$bug.err.txt" `
    -NoNewWindow -PassThru
Start-Sleep 10
$alive = -not $p.HasExited
# Wait for its end: until then it still holds the file that is read next.
if ($alive) { Stop-Process -Id $p.Id -Force; $p.WaitForExit() }
Check 'scorebug: still running after 10 s' $alive
$said = [IO.File]::ReadAllText("$bug.err.txt")
Check 'scorebug: lists its shortcuts, and no FAIL' (
    ($said -match 'Press Ctrl\+C in this window to stop\.') -and ($said -notmatch '(?m)^FAIL '))
# Its settings file is no seeded one: the scorebug makes it at its first start.
Check 'scorebug: made its settings file' (Test-Path (Join-Path $cfgDir 'scorebug.toml'))
# No window has a game here, so check that what it would draw and read with is
# in the bundle: a bar, a font and its license, the team names, the templates
# of the game's letters, and the compiled package it only loads at its first
# window. (Its start has looked for that one and for comtypes, which is in the
# bundle's archive, or it would have said FAIL Missing.)
foreach ($file in 'athc\scorebug\images\bars\cbs.png', 'athc\scorebug\fonts\RobotoFlex.ttf',
                  'athc\scorebug\fonts\RobotoFlex-OFL.txt', 'athc\scorebug\data\teams.txt',
                  'athc\scorebug\data\templates.npz',
                  'athc\scorebug\data\results-letters.npz', 'windows_capture') {
    Check "scorebug: $file bundled" (Test-Path (Join-Path $app "_internal\$file"))
}

# Close what config edit, config reveal and the standings and fpi pages opened.
Get-Process notepad, msedge -ErrorAction SilentlyContinue | Stop-Process -Force
(New-Object -ComObject Shell.Application).Windows() | ForEach-Object { $_.Quit() }

# --- extra steps: the caller's own checks (release-test.ps1 -ExtraSteps) -----
if (Test-Path $extra) { . $extra }

# --- upgrade (same setup.exe over the install) -------------------------------
$marker  = Join-Path $app '_internal\STALE_MARKER.txt'
$settings = Join-Path $cfgDir 'athc.toml'
$rules   = Join-Path $leagues 'PNFL\gameplan.toml'
$deleted = Join-Path $leagues 'PCFL\scheduler.toml'
$readme  = Join-Path $app 'README.txt'
$commands = Join-Path $app 'gameplan.txt'
Set-Content $marker 'left over from an older bundle'
Add-Content $settings '# user-edit-marker'
Add-Content $rules '# user-edit-marker'
Add-Content $commands 'old-doc-marker'
Remove-Item $deleted, $readme
Start-Process $setup -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', "/LOG=$out\install2.log" -Wait
Check 'upgrade: stale file wiped from _internal'  (-not (Test-Path $marker))
Check 'upgrade: edited athc.toml left alone'      ((Get-Content $settings -Raw) -match 'user-edit-marker')
Check 'upgrade: edited rule TOML left alone'      ((Get-Content $rules -Raw) -match 'user-edit-marker')
Check 'upgrade: missing seeded file added back'   (Test-Path $deleted)
Check 'upgrade: deleted README.txt added back'    (Test-Path $readme)
Check 'upgrade: docs refreshed (old gameplan.txt replaced)' (
    (Test-Path $commands) -and -not ((Get-Content $commands -Raw) -match 'old-doc-marker'))
Check 'upgrade: user-added league left alone'     (Test-Path (Join-Path $testLeague 'league.toml'))
$ver2 = (& $exe --version 2>&1 | Out-String).Trim()
Check "upgrade: athc still runs (got '$ver2')"    ($ver2 -match [regex]::Escape($version))

# --- upgrade from 0.1.0: its rules files are replaced -------------------------
# athc cannot read 0.1.0's gameplan.toml any more, and a profile.toml from
# 1.0.0 or older bans every punt and field goal, so setup replaces each when the
# installed version (faked here) is older than the release that changed it, and
# nothing else.
$uninstallKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{A60A37FC-32E8-41F5-BF9E-C78F8A2C53C2}_is1'
$installed = (Get-ItemProperty $uninstallKey).DisplayVersion
$rules2  = Join-Path $leagues 'PCFL\gameplan.toml'
$profileRules = Join-Path $leagues 'PNFL\profile.toml'
$profileRules2 = Join-Path $leagues 'PCFL\profile.toml'
Add-Content $rules2 '# user-edit-marker'
Add-Content $profileRules '# user-edit-marker'
Add-Content $profileRules2 '# user-edit-marker'
Set-ItemProperty $uninstallKey -Name DisplayVersion -Value '0.1.0'
Start-Process $setup -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', "/LOG=$out\install3.log" -Wait
Check 'upgrade from 0.1.0: PNFL gameplan.toml replaced' (-not ((Get-Content $rules -Raw) -match 'user-edit-marker'))
Check 'upgrade from 0.1.0: PCFL gameplan.toml replaced' (-not ((Get-Content $rules2 -Raw) -match 'user-edit-marker'))
Check 'upgrade from 0.1.0: edited athc.toml left alone' ((Get-Content $settings -Raw) -match 'user-edit-marker')
Check 'upgrade from 0.1.0: PNFL profile.toml replaced' (-not ((Get-Content $profileRules -Raw) -match 'user-edit-marker'))
Check 'upgrade from 0.1.0: PCFL profile.toml replaced' (-not ((Get-Content $profileRules2 -Raw) -match 'user-edit-marker'))
Check 'upgrade from 0.1.0: user-added league left alone' (Test-Path (Join-Path $testLeague 'gameplan.toml'))
Check "upgrade from 0.1.0: installed version is $installed again" ((Get-ItemProperty $uninstallKey).DisplayVersion -eq $installed)

# --- upgrade from 1.0.0: its profile rules are replaced -----------------------
# 1.0.0 is the newest version whose profile.toml is replaced; its gameplan.toml
# is one athc still reads, so that edited file is kept.
Add-Content $rules '# user-edit-marker'
Add-Content $profileRules '# user-edit-marker'
Add-Content $profileRules2 '# user-edit-marker'
Set-ItemProperty $uninstallKey -Name DisplayVersion -Value '1.0.0'
Start-Process $setup -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', "/LOG=$out\install3b.log" -Wait
Check 'upgrade from 1.0.0: PNFL profile.toml replaced' (-not ((Get-Content $profileRules -Raw) -match 'user-edit-marker'))
Check 'upgrade from 1.0.0: PCFL profile.toml replaced' (-not ((Get-Content $profileRules2 -Raw) -match 'user-edit-marker'))
Check 'upgrade from 1.0.0: edited gameplan.toml left alone' ((Get-Content $rules -Raw) -match 'user-edit-marker')
Check "upgrade from 1.0.0: installed version is $installed again" ((Get-ItemProperty $uninstallKey).DisplayVersion -eq $installed)

# --- newer version installed: setup refuses and changes nothing ---------------
# The upgrades above are the same version over itself and over an older one;
# one patch newer is refused. Newer than the installed version, which is the
# tested setup.exe's own and can differ from athc's when -SetupExe names
# another build.
$parts = (Get-ItemProperty $uninstallKey).DisplayVersion.Split('.')
$parts[-1] = [string]([int]$parts[-1] + 1)
$newer = $parts -join '.'
Set-ItemProperty $uninstallKey -Name DisplayVersion -Value $newer
Set-Content $marker 'left by the newer install'
$p = Start-Process $setup -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', "/LOG=$out\install4.log" -Wait -PassThru
Check "newer installed ($newer): setup refuses (exit $($p.ExitCode))" ($p.ExitCode -ne 0)
Check 'newer installed: install folder untouched'  (Test-Path $marker)
Check 'newer installed: installed version unchanged' ((Get-ItemProperty $uninstallKey).DisplayVersion -eq $newer)
# The uninstaller removes only what setup installed; the marker would keep the folder.
Remove-Item $marker -ErrorAction SilentlyContinue

# --- uninstall ---------------------------------------------------------------
Start-Process (Join-Path $app 'unins000.exe') -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART' -Wait
$limit = (Get-Date).AddSeconds(20)   # the uninstaller's final cleanup is async
while (((Test-Path $app) -or (Test-Path $cfgDir)) -and (Get-Date) -lt $limit) { Start-Sleep 1 }
Check 'uninstall: install folder removed'         (-not (Test-Path $app))
Check 'uninstall: %LOCALAPPDATA%\athc removed'    (-not (Test-Path $cfgDir))
Check 'uninstall: start-menu folder removed'      (-not (Test-Path $menu))
$regPath2 = (Get-ItemProperty 'HKCU:\Environment' -ErrorAction SilentlyContinue).Path
Check 'uninstall: install folder off user PATH'   (-not ($regPath2 -like "*$app*"))

Add-Content $results "SUMMARY  $pass pass, $fail fail"
Stop-Transcript | Out-Null
# The host stops the sandbox once it sees this file (release-test.ps1).
Set-Content (Join-Path $out 'DONE') 'done'
