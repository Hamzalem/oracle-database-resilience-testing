param(
    [Parameter(Mandatory=$true)]
    [string]$Pythonw
)

$ErrorActionPreference = "Stop"

$nom = "CCC-Network-Rescue"
$racine = Split-Path $PSScriptRoot -Parent
$script = Join-Path $PSScriptRoot "ccc_network_rescue_silent.py"

function Verifier($condition, $message) {
    if (-not $condition) {
        throw "REFUS : $message"
    }

    Write-Host "$message : OK"
}


function Test-ProtectionSecours {
$tache = Get-ScheduledTask -TaskName $nom
$info = Get-ScheduledTaskInfo -TaskName $nom

Verifier ((Get-Service Schedule).Status -eq "Running") "Planificateur actif"

Verifier ($tache.State -eq "Ready") "Tache disponible"

Verifier ($tache.Settings.Enabled -eq $true) "Tache activee"

Verifier (@($tache.Actions).Count -eq 1) "Action unique"

$action = @($tache.Actions)[0]

Verifier (Test-Path $Pythonw -PathType Leaf) "Executable present"

Verifier (Test-Path $script -PathType Leaf) "Lanceur present"

Verifier ($action.Execute -eq $Pythonw) "Executable conforme"

Verifier ($action.Arguments -eq ('"' + $script + '"')) "Arguments conformes"

Verifier ($action.WorkingDirectory -eq $racine) "Repertoire conforme"

Verifier ($tache.Settings.MultipleInstances -eq "IgnoreNew") "Executions simultanees interdites"

Verifier ($info.LastTaskResult -eq 0) "Derniere execution reussie"

$maintenant = Get-Date
$age = ($maintenant - $info.LastRunTime).TotalSeconds
$prochaine = ($info.NextRunTime - $maintenant).TotalSeconds

Verifier ($age -ge 0 -and $age -le 180) "Execution recente"

Verifier ($prochaine -ge 0 -and $prochaine -le 120) "Prochaine execution proche"

Verifier (@($tache.Triggers).Count -eq 1) "Declencheur unique"

$trigger = @($tache.Triggers)[0]

Verifier ($trigger.Repetition.Interval -eq "PT1M") "Intervalle de 60 secondes"

[xml]$definition = Export-ScheduledTask -TaskName $nom

$ns = New-Object System.Xml.XmlNamespaceManager($definition.NameTable)

$ns.AddNamespace("t", $definition.DocumentElement.NamespaceURI)

Verifier ($null -eq $definition.SelectSingleNode("//t:Triggers/*/t:Repetition/t:Duration", $ns)) "Repetition sans expiration"

Verifier ($null -eq $definition.SelectSingleNode("//t:Triggers/*/t:EndBoundary", $ns)) "Declencheur sans expiration"

Write-Host "`nNETWORK RESCUE PREFLIGHT : OK"
Write-Host "Aucune perturbation injectee."

}

$chronometre = [System.Diagnostics.Stopwatch]::StartNew()

while ($true) {
    try {
        Test-ProtectionSecours
        break
    }
    catch {
        if ($chronometre.Elapsed.TotalSeconds -ge 8) {
            throw
        }

        Write-Host "Nouvelle tentative de verification..."
        Start-Sleep -Milliseconds 500
    }
}
