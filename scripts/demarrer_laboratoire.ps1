# Oracle Resilience - Demarrage du laboratoire
# Execution locale uniquement

$ErrorActionPreference = "Stop"

$conteneurs = @(
    "oracle-lab",
    "toxiproxy-lab",
    "prometheus-lab",
    "grafana-lab"
)

Write-Host "=== Verification des conteneurs ==="

foreach ($nom in $conteneurs) {
    $etat = & docker inspect --format '{{.State.Running}}' $nom 2>$null

    if ($LASTEXITCODE -ne 0) {
        throw "Conteneur introuvable : $nom"
    }

    if ($etat.Trim() -eq "true") {
        Write-Host "$nom : deja actif"
    }
    else {
        Write-Host "Demarrage de $nom..."
        & docker start $nom | Out-Null

        if ($LASTEXITCODE -ne 0) {
            throw "Echec du demarrage : $nom"
        }
    }
}

Write-Host "=== Attente de Toxiproxy ==="

$pret = $false

for ($i = 1; $i -le 30; $i++) {
    $null = & curl.exe --noproxy "*" -sS --fail `
        --max-time 2 "http://127.0.0.1:8474/proxies" 2>$null

    if ($LASTEXITCODE -eq 0) {
        $pret = $true
        break
    }

    Start-Sleep -Seconds 2
}

if (-not $pret) {
    throw "Toxiproxy ne repond pas."
}

Write-Host "=== Initialisation du proxy Oracle ==="

& "$PSScriptRoot\initialiser_toxiproxy.ps1"

Write-Host "=== Verification finale ==="

$reponse = & curl.exe --noproxy "*" -sS --fail `
    "http://127.0.0.1:8474/proxies/oracle-proxy"

if ($LASTEXITCODE -ne 0) {
    throw "Proxy Oracle introuvable."
}

$proxy = $reponse | ConvertFrom-Json

if (-not $proxy.enabled) {
    throw "Le proxy Oracle est desactive."
}

if (@($proxy.toxics | Where-Object { $null -ne $_ }).Count -gt 0) {
    throw "Des perturbations reseau sont encore presentes."
}

Write-Host "Laboratoire Docker pret."
Write-Host "Proxy Oracle actif, sans perturbations."
Write-Host "FastAPI doit etre demarre separement sur Windows."