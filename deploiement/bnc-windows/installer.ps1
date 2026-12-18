# Installation du programme « Récupérer les sauvegardes » sur l'ordinateur Windows du BNC.
# À lancer UNE fois, depuis ce dossier : clic droit sur installer.ps1 → « Exécuter avec PowerShell ».
# Étapes :
#   1. crée la clé de connexion de cet ordinateur (fichier « cle-copie-bnc », à ne jamais copier
#      ailleurs) et affiche sa partie PUBLIQUE à envoyer au mainteneur ;
#   2. enregistre l'empreinte du serveur (à comparer avec celle donnée par le mainteneur) ;
#   3. enregistre le jeton « copie reçue », chiffré par Windows pour ce compte ;
#   4. crée la tâche planifiée : chaque lundi à 10 h, et à chaque ouverture de session ; si
#      l'ordinateur était éteint, la tâche part dès qu'il est rallumé.
[CmdletBinding()]
param([string]$Reglages = (Join-Path $PSScriptRoot "reglages.txt"))
$ErrorActionPreference = "Stop"

function Etape([string]$t) { Write-Host ""; Write-Host "== $t" -ForegroundColor Cyan }

if (-not (Get-Command ssh-keygen -ErrorAction SilentlyContinue)) {
    throw "Le client OpenSSH de Windows manque : Paramètres → Applications → Fonctionnalités facultatives → « Client OpenSSH »."
}
if (-not (Test-Path -LiteralPath $Reglages)) {
    throw "Copiez d'abord reglages.exemple.txt en reglages.txt et complétez-le."
}
$R = @{}
foreach ($l in Get-Content -LiteralPath $Reglages -Encoding UTF8) {
    $l = $l.Trim(); if ($l -eq "" -or $l.StartsWith("#")) { continue }
    $i = $l.IndexOf("="); if ($i -gt 0) { $R[$l.Substring(0, $i).Trim()] = $l.Substring($i + 1).Trim() }
}
$port = if ($R.PORT) { $R.PORT } else { "22" }
$cle = Join-Path $PSScriptRoot "cle-copie-bnc"
$hotes = Join-Path $PSScriptRoot "hotes-connus.txt"
$jeton = Join-Path $PSScriptRoot "jeton.secret"

Etape "1/4 Clé de connexion de cet ordinateur"
if (-not (Test-Path -LiteralPath $cle)) {
    & ssh-keygen -q -t ed25519 -N '""' -C "copie-bnc@$env:COMPUTERNAME" -f $cle
    if ($LASTEXITCODE -ne 0) { & ssh-keygen -q -t ed25519 -N "" -C "copie-bnc@$env:COMPUTERNAME" -f $cle }
}
# Seul ce compte Windows peut lire la clé privée.
& icacls $cle /inheritance:r /grant:r "$($env:USERNAME):(R,W)" | Out-Null
Write-Host "Envoyez au mainteneur la ligne suivante (clé PUBLIQUE, sans danger) :"
Write-Host (Get-Content -LiteralPath "$cle.pub") -ForegroundColor Yellow

Etape "2/4 Empreinte du serveur"
$ErrorActionPreference = "Continue"  # Windows PowerShell 5.1 : messages de ssh-keyscan
$scan = & ssh-keyscan -p $port -t ed25519 $R.SERVEUR 2>$null
$ErrorActionPreference = "Stop"
if (-not $scan) { throw "Le serveur $($R.SERVEUR) ne répond pas (port $port)." }
Set-Content -LiteralPath $hotes -Value $scan -Encoding ASCII
Write-Host "Empreinte du serveur :"
& ssh-keygen -lf $hotes
$ok = Read-Host "Est-elle identique à celle donnée par le mainteneur ? (oui/non)"
if ($ok -ne "oui") { Remove-Item -LiteralPath $hotes; throw "Installation arrêtée : empreinte non confirmée." }

Etape "3/4 Jeton « copie reçue »"
$s = Read-Host "Collez le jeton donné par le mainteneur (rien ne s'affiche)" -AsSecureString
if ($s.Length -gt 0) {
    $s | ConvertFrom-SecureString | Set-Content -LiteralPath $jeton -Encoding ASCII
    Write-Host "Jeton enregistré (chiffré par Windows, lisible par ce compte seulement)."
} else { Write-Host "Aucun jeton : le site ne sera pas prévenu des copies." }

Etape "4/4 Tâche planifiée"
$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$PSScriptRoot\recuperer_sauvegardes.ps1`""
$declencheurs = @(
    (New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At 10am),
    (New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME)
)
$declencheurs[1].Delay = "PT10M"  # 10 minutes après l'ouverture de session (le temps d'Internet)
$options = New-ScheduledTaskSettingsSet -StartWhenAvailable -RunOnlyIfNetworkAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Hours 4)
Register-ScheduledTask -TaskName "siteArm - Recuperer les sauvegardes" -Action $action `
    -Trigger $declencheurs -Settings $options -Force | Out-Null
Write-Host "Tâche « siteArm - Recuperer les sauvegardes » créée."

Write-Host ""
Write-Host "Installation terminée. Quand le mainteneur aura ajouté la clé publique sur le serveur,"
Write-Host "faites un premier essai : double clic sur « Recuperer les sauvegardes.cmd »."
