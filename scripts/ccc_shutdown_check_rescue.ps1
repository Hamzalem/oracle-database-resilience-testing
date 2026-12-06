$ErrorActionPreference = "Stop"

$nom = "CCC-Oracle-Shutdown-Rescue"
$racine = Split-Path $PSScriptRoot -Parent

$venv = (Resolve-Path "$racine\.venv\Scripts\python.exe").Path

$base = & $venv -c 'import sys; print(sys._base_executable)'

if ($LASTEXITCODE -ne 0 -or -not $base) {
    throw "REFUS : Python de base introuvable"
}

$python = (Resolve-Path (
    Join-Path (Split-Path $base -Parent) "pythonw.exe"
)).Path

$script = (Resolve-Path "$PSScriptRoot\ccc_shutdown_rescue_silent.py").Path

$rescue = (Resolve-Path "$PSScriptRoot\ccc_shutdown_rescue.py").Path

function Verifier($condition, $message) {

    if (-not $condition) {
        throw "REFUS : $message"
    }

    Write-Host "$message : OK"
}


function Test-ProtectionSecours {
    Write-Host "=== VERIFICATION PROTECTION DE SECOURS ==="

    $tache = Get-ScheduledTask -TaskName $nom
    $info = Get-ScheduledTaskInfo -TaskName $nom

    Verifier `
        ((Get-Service Schedule).Status -eq "Running") `
        "Planificateur Windows actif"

    Verifier `
        ($tache.State -eq "Ready") `
        "Tache de secours disponible"

    Verifier `
        ($tache.Settings.Enabled -eq $true) `
        "Tache activee"

    Verifier `
        (@($tache.Actions).Count -eq 1) `
        "Action unique"

    $action = @($tache.Actions)[0]

    Verifier `
        ($action.Execute -eq $python) `
        "Executable Python conforme"

    Verifier `
        ($action.Arguments -eq ('"' + $script + '"')) `
        "Script secours conforme"

    Verifier `
        ($action.WorkingDirectory -eq $racine) `
        "Repertoire de travail conforme"

    Verifier `
        ($tache.Settings.MultipleInstances -eq "IgnoreNew") `
        "Executions simultanees interdites"

    Verifier `
        ($info.LastTaskResult -eq 0) `
        "Derniere execution reussie"

    $maintenant = Get-Date

    $age = ($maintenant - $info.LastRunTime).TotalSeconds

    Verifier `
        ($age -ge 0 -and $age -le 180) `
        "Derniere execution recente"

    $prochaine = ($info.NextRunTime - $maintenant).TotalSeconds

    Verifier `
        ($prochaine -ge 0 -and $prochaine -le 120) `
        "Prochaine execution proche"

    Verifier `
        (@($tache.Triggers).Count -eq 1) `
        "Declencheur unique"

    $trigger = @($tache.Triggers)[0]

    $intervalle = [System.Xml.XmlConvert]::ToTimeSpan(
        $trigger.Repetition.Interval
    )

    Verifier `
        ($intervalle.TotalSeconds -eq 60) `
        "Intervalle de secours 60 secondes"

    [xml]$definition = Export-ScheduledTask -TaskName $nom

    $ns = New-Object System.Xml.XmlNamespaceManager(
        $definition.NameTable
    )

    $ns.AddNamespace(
        "t", $definition.DocumentElement.NamespaceURI
    )

    Verifier `
        ($null -eq $definition.SelectSingleNode(
            "//t:Triggers/*/t:Repetition/t:Duration", $ns
        )) `
        "Repetition sans date de fin"

    Verifier `
        ($null -eq $definition.SelectSingleNode(
            "//t:Triggers/*/t:EndBoundary", $ns
        )) `
        "Aucune expiration du declencheur"

    Write-Host "`n=== BILAN FINAL ==="
    Write-Host "SHUTDOWN RESCUE PREFLIGHT : OK"
    Write-Host "Aucune commande Docker executee."
    Write-Host "Aucun arret Oracle effectue."

}

$chronometre = [System.Diagnostics.Stopwatch]::StartNew()

while ($true) {

    try {

        Test-ProtectionSecours

        break

    } catch {

        if ($chronometre.Elapsed.TotalSeconds -ge 8) {
            throw
        }

        Write-Host "Verification temporairement non satisfaite."
        Write-Host "Nouvelle tentative de verification..."

        Start-Sleep -Milliseconds 500
    }
}
