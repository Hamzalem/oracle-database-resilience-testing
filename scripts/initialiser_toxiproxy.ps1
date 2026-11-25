# Initialisation automatique du proxy Oracle
# Projet Oracle Resilience

$ErrorActionPreference = "Stop"

$api = "http://127.0.0.1:8474"

Write-Host "Verification de Toxiproxy..."

$resultat = & curl.exe --noproxy "*" -sS --fail "$api/proxies"

if ($LASTEXITCODE -ne 0) {
    throw "Impossible de contacter Toxiproxy."
}

$proxies = $resultat | ConvertFrom-Json

if ($proxies.PSObject.Properties.Name -contains "oracle-proxy") {
    Write-Host "Le proxy oracle-proxy existe deja."
}
else {
    Write-Host "Creation du proxy oracle-proxy..."

    $config = @{
        name = "oracle-proxy"
        listen = "0.0.0.0:21521"
        upstream = "oracle-lab:1521"
        enabled = $true
    } | ConvertTo-Json -Compress

    $reponse = $config | & curl.exe --noproxy "*" -sS --fail `
        -X POST "$api/proxies" `
        -H "Content-Type: application/json" `
        --data-binary "@-"

    if ($LASTEXITCODE -ne 0) {
        throw "Echec de creation du proxy Oracle."
    }

    Write-Host $reponse
    Write-Host "Proxy cree avec succes."
}

Write-Host "Configuration actuelle :"
& curl.exe --noproxy "*" -sS --fail "$api/proxies"