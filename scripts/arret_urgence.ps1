# Oracle Resilience - Arret d'urgence
# Uniquement pour le laboratoire local

$ErrorActionPreference = "Stop"

$api = "http://127.0.0.1:8474"
$url = "$api/proxies/oracle-proxy"

Write-Host "=== ARRET D'URGENCE TOXIPROXY ==="

# Verifier la disponibilite de Toxiproxy
$json = & curl.exe --noproxy "*" -sS --fail `
    --max-time 8 "$api/proxies"

if ($LASTEXITCODE -ne 0) {
    throw "Toxiproxy est inaccessible."
}

$liste = $json | ConvertFrom-Json

# Recreer le proxy s'il a disparu
if ($liste.PSObject.Properties.Name -notcontains "oracle-proxy") {
    Write-Host "Proxy absent : initialisation..."
    & "$PSScriptRoot\initialiser_toxiproxy.ps1"
    if (-not $?) {
        throw "Initialisation du proxy echouee."
    }
}

# Lire la configuration actuelle
$json = & curl.exe --noproxy "*" -sS --fail `
    --max-time 8 $url

if ($LASTEXITCODE -ne 0) {
    throw "Impossible de lire le proxy."
}

$proxy = $json | ConvertFrom-Json

if ($proxy.upstream -ne "oracle-lab:1521") {
    throw "Destination inattendue : intervention annulee."
}

# Supprimer les perturbations actives
foreach ($toxic in @($proxy.toxics | Where-Object { $null -ne $_ })) {
    $nom = [Uri]::EscapeDataString($toxic.name)

    Write-Host "Suppression du toxic : $($toxic.name)"

    & curl.exe --noproxy "*" -sS --fail `
        --max-time 8 -o NUL -X DELETE `
        "$url/toxics/$nom"

    if ($LASTEXITCODE -ne 0) {
        throw "Echec de suppression : $($toxic.name)"
    }
}

# Reactiver les communications Oracle
'{"enabled":true}' | & curl.exe --noproxy "*" -sS --fail `
    --max-time 8 -X POST $url `
    -H "Content-Type: application/json" `
    --data-binary "@-" | Out-Null

if ($LASTEXITCODE -ne 0) {
    throw "Echec de reactivation du proxy."
}

# Verification finale
$json = & curl.exe --noproxy "*" -sS --fail `
    --max-time 8 $url

if ($LASTEXITCODE -ne 0) {
    throw "Verification finale impossible."
}

$etat = $json | ConvertFrom-Json
$nombre = @($etat.toxics | Where-Object { $null -ne $_ }).Count

if (-not $etat.enabled -or $nombre -ne 0) {
    throw "ALERTE : etat normal non confirme."
}

Write-Host "=== RETABLISSEMENT CONFIRME ==="
Write-Host "Proxy Oracle : actif"
Write-Host "Perturbations restantes : 0"
Write-Host "Verifier separément que le conteneur Oracle fonctionne."