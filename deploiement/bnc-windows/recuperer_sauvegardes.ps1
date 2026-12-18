# Récupérer les sauvegardes du site sur le disque du Bureau National de Commandement.
#
# Ce programme tourne sur l'ordinateur Windows du BNC (double clic sur
# « Recuperer les sauvegardes.cmd », ou tâche planifiée créée par installer.ps1). Il :
#   1. vérifie que le disque de sauvegarde est branché et qu'il reste de la place ;
#   2. demande au serveur la liste des sauvegardes (compte SFTP en LECTURE SEULE) ;
#   3. télécharge celles qui manquent sur le disque, puis compare l'empreinte SHA-256 de chaque
#      copie à celle calculée par le serveur : une copie abîmée est effacée, jamais gardée ;
#   4. signale au site « copie reçue » (la page « Santé du site » du BNC le montre) ;
#   5. range le disque : toutes les copies des JOURS_GARDER derniers jours, puis la première
#      copie de chaque mois pendant MOIS_GARDER mois ; le reste est effacé.
#
# Les sauvegardes sont chiffrées : sans la clé PRIVÉE du BNC, elles sont illisibles, même pour
# qui vole ce disque. Ce programme ne les ouvre jamais.
#
# Réglages : fichier « reglages.txt » à côté de ce programme (modèle : reglages.exemple.txt).
# Guide : LISEZMOI.md. Aucun mot de passe n'est écrit ici.

[CmdletBinding()]
param(
    [string]$Reglages = (Join-Path $PSScriptRoot "reglages.txt"),
    [switch]$SansAccuse  # pour un essai : ne prévient pas le site
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version 3
# Windows PowerShell 5.1 : imposer TLS 1.2 pour parler au site en HTTPS.
try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 } catch { }
$MotifNom = '^siteArm-sauvegarde-(\d{4})-(\d{2})-(\d{2})_(\d{2})h(\d{2})\.tar\.gz\.gpg$'

function Lire-Reglages([string]$Chemin) {
    if (-not (Test-Path -LiteralPath $Chemin)) {
        throw "Fichier de réglages introuvable : $Chemin (copiez reglages.exemple.txt en reglages.txt)."
    }
    $r = @{}
    foreach ($ligne in Get-Content -LiteralPath $Chemin -Encoding UTF8) {
        $l = $ligne.Trim()
        if ($l -eq "" -or $l.StartsWith("#")) { continue }
        $i = $l.IndexOf("=")
        if ($i -lt 1) { continue }
        $r[$l.Substring(0, $i).Trim()] = $l.Substring($i + 1).Trim()
    }
    foreach ($obligatoire in "SERVEUR", "UTILISATEUR", "DOSSIER_DISTANT", "DOSSIER_LOCAL") {
        if (-not $r[$obligatoire]) { throw "Réglage manquant dans $Chemin : $obligatoire" }
    }
    $defauts = @{
        PORT = "22"; JOURS_GARDER = "30"; MOIS_GARDER = "12"; ESPACE_MIN_GO = "5"; ADRESSE_SITE = ""
        CLE_SSH = (Join-Path $PSScriptRoot "cle-copie-bnc")
        HOTES_CONNUS = (Join-Path $PSScriptRoot "hotes-connus.txt")
        JETON = (Join-Path $PSScriptRoot "jeton.secret")
    }
    foreach ($k in $defauts.Keys) { if (-not $r[$k]) { $r[$k] = $defauts[$k] } }
    return $r
}

function Ecrire([string]$Texte) {
    $ligne = "{0:dd/MM/yyyy HH:mm:ss}  {1}" -f (Get-Date), $Texte
    Write-Host $ligne
    if ($script:Journal) { Add-Content -LiteralPath $script:Journal -Value $ligne -Encoding UTF8 }
}

function Lancer-Sftp([hashtable]$R, [string[]]$Commandes) {
    # sftp en mode « lot » : jamais de question, refus si la clé du serveur a changé.
    $lot = New-TemporaryFile
    try {
        Set-Content -LiteralPath $lot -Value $Commandes -Encoding ASCII
        # Windows PowerShell 5.1 transforme chaque ligne d'erreur d'un programme en exception
        # quand ErrorActionPreference vaut Stop : on juge sur le code de sortie seulement.
        $ErrorActionPreference = "Continue"
        $sortie = & sftp -q -b $lot.FullName -P $R.PORT -i $R.CLE_SSH `
            -o BatchMode=yes -o StrictHostKeyChecking=yes `
            -o "UserKnownHostsFile=$($R.HOTES_CONNUS)" -o ConnectTimeout=30 `
            "$($R.UTILISATEUR)@$($R.SERVEUR)" 2>&1
        if ($LASTEXITCODE -ne 0) {
            throw "Le serveur n'a pas répondu comme prévu (sftp, code $LASTEXITCODE) : $($sortie -join ' ')"
        }
        return $sortie
    } finally { Remove-Item -LiteralPath $lot -Force -ErrorAction SilentlyContinue }
}

function Lire-Jeton([hashtable]$R) {
    if ($env:JETON_COPIE_BNC) { return $env:JETON_COPIE_BNC }
    if (-not (Test-Path -LiteralPath $R.JETON)) { return "" }
    # Jeton chiffré par Windows pour CE compte sur CET ordinateur (installer.ps1).
    $s = Get-Content -LiteralPath $R.JETON -Raw | ConvertTo-SecureString
    return [System.Net.NetworkCredential]::new("", $s).Password
}

function Date-De([string]$Nom) {
    $m = [regex]::Match($Nom, $MotifNom)
    return [datetime]::new([int]$m.Groups[1].Value, [int]$m.Groups[2].Value, [int]$m.Groups[3].Value,
        [int]$m.Groups[4].Value, [int]$m.Groups[5].Value, 0)
}

function Empreinte([string]$Chemin) {
    return (Get-FileHash -LiteralPath $Chemin -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Empreinte-Attendue([string]$Chemin) {
    $t = (Get-Content -LiteralPath $Chemin -Raw).Trim() -split '\s+'
    if ($t.Count -lt 1 -or $t[0] -notmatch '^[0-9a-fA-F]{64}$') { throw "Empreinte illisible : $Chemin" }
    return $t[0].ToLowerInvariant()
}

function A-Garder([string[]]$Noms, [int]$Jours, [int]$Mois, [datetime]$Maintenant) {
    # Toutes les copies des $Jours derniers jours ; au-delà, la première de chaque mois pendant
    # $Mois mois. La plus récente est toujours gardée.
    $garder = [System.Collections.Generic.HashSet[string]]::new()
    $tries = $Noms | Sort-Object { Date-De $_ }
    if ($tries) { [void]$garder.Add(@($tries)[-1]) }
    $vusMois = @{}
    $limiteMois = $Maintenant.AddMonths(-$Mois)
    foreach ($n in $tries) {
        $d = Date-De $n
        if ($d -ge $Maintenant.AddDays(-$Jours)) { [void]$garder.Add($n); continue }
        $cle = "{0:yyyy-MM}" -f $d
        if ($d -ge $limiteMois -and -not $vusMois.ContainsKey($cle)) {
            $vusMois[$cle] = $true; [void]$garder.Add($n)
        }
    }
    return $garder
}

# ---------------------------------------------------------------------------------------------
$R = Lire-Reglages $Reglages
$racine = $R.DOSSIER_LOCAL
if (-not (Test-Path -LiteralPath $racine -PathType Container)) {
    Write-Host "Le disque de sauvegarde n'est pas branché (dossier introuvable : $racine)."
    Write-Host "Branchez le disque du BNC, puis relancez le programme."
    exit 2
}
$copies = Join-Path $racine "copies"
New-Item -ItemType Directory -Force -Path $copies | Out-Null
$script:Journal = Join-Path $racine "journal-des-copies.txt"
Ecrire "Début de la récupération des sauvegardes."

try {
    $lecteur = [System.IO.DriveInfo]::new([System.IO.Path]::GetPathRoot((Resolve-Path $racine).Path))
    $libreGo = [math]::Round($lecteur.AvailableFreeSpace / 1GB, 1)
    if ($libreGo -lt [double]$R.ESPACE_MIN_GO) {
        throw "Plus assez de place sur le disque ($libreGo Go libres, minimum $($R.ESPACE_MIN_GO) Go)."
    }

    $distant = $R.DOSSIER_DISTANT.TrimEnd("/")
    $liste = Lancer-Sftp $R @("ls -1 $distant")
    $surServeur = @($liste | ForEach-Object { ($_ -split '/')[-1].Trim() } |
        Where-Object { $_ -match $MotifNom } | Sort-Object -Unique)
    if ($surServeur.Count -eq 0) { throw "Aucune sauvegarde trouvée sur le serveur ($distant)." }
    Ecrire "$($surServeur.Count) sauvegarde(s) sur le serveur."

    # La règle de conservation s'applique AVANT le téléchargement : une copie trop ancienne pour
    # être gardée n'est jamais téléchargée.
    $dejaLa = @(Get-ChildItem -LiteralPath $copies -File | Where-Object { $_.Name -match $MotifNom } |
        ForEach-Object Name)
    $tous = @($surServeur + $dejaLa | Sort-Object -Unique)
    $garder = A-Garder $tous ([int]$R.JOURS_GARDER) ([int]$R.MOIS_GARDER) (Get-Date)

    $nouvelles = 0
    foreach ($nom in $surServeur) {
        $final = Join-Path $copies $nom
        if ((Test-Path -LiteralPath $final) -or -not $garder.Contains($nom)) { continue }
        $part = "$final.part"; $somme = "$final.sha256"
        Remove-Item -LiteralPath $part, $somme -Force -ErrorAction SilentlyContinue
        Ecrire "Téléchargement de $nom…"
        # Barres obliques « / » : sftp lit mal les « \ » de Windows dans ses commandes.
        $s = $somme -replace '\\', '/'; $p = $part -replace '\\', '/'
        Lancer-Sftp $R @("get `"$distant/$nom.sha256`" `"$s`"", "get `"$distant/$nom`" `"$p`"") | Out-Null
        $attendue = Empreinte-Attendue $somme
        $obtenue = Empreinte $part
        if ($obtenue -ne $attendue) {
            Remove-Item -LiteralPath $part, $somme -Force
            throw "Copie abîmée pendant le téléchargement : $nom (effacée ; relancez le programme)."
        }
        Move-Item -LiteralPath $part -Destination $final
        $nouvelles++
        Ecrire "  copie vérifiée ($([math]::Round((Get-Item $final).Length / 1MB, 1)) Mo)."
    }

    # Accusé pour la plus récente copie du disque, revérifiée : le site sait que le BNC est venu
    # et qu'il possède une copie entière de la dernière sauvegarde.
    $locales = @(Get-ChildItem -LiteralPath $copies -File | Where-Object { $_.Name -match $MotifNom } |
        ForEach-Object Name)
    $derniere = @($locales | Sort-Object { Date-De $_ })[-1]
    $cheminDerniere = Join-Path $copies $derniere
    $empreinte = Empreinte $cheminDerniere
    if ($empreinte -ne (Empreinte-Attendue "$cheminDerniere.sha256")) {
        throw "La copie $derniere du disque ne correspond plus à son empreinte : disque à vérifier."
    }
    if ($SansAccuse -or -not $R.ADRESSE_SITE) {
        Ecrire "Accusé au site non envoyé (essai ou ADRESSE_SITE vide)."
    } else {
        $jeton = Lire-Jeton $R
        if (-not $jeton) { throw "Jeton introuvable : lancez installer.ps1 pour l'enregistrer." }
        $corps = @{ fichier = $derniere; sha256 = $empreinte; taille = (Get-Item $cheminDerniere).Length } |
            ConvertTo-Json -Compress
        try {
            Invoke-RestMethod -Method Post -Uri ($R.ADRESSE_SITE.TrimEnd("/") + "/securite/copie-recue/") `
                -Headers @{ Authorization = "Bearer $jeton" } -ContentType "application/json" `
                -Body $corps -TimeoutSec 60 | Out-Null
        } catch {
            $code = 0
            if ($_.Exception.Response) { $code = [int]$_.Exception.Response.StatusCode }
            $raison = switch ($code) {
                403 { "le site a refusé le jeton (à renouveler avec le mainteneur, puis installer.ps1)" }
                404 { "le site n'attend pas d'accusé (réglage DJANGO_JETON_COPIE_BNC absent)" }
                409 { "l'empreinte ne correspond pas à celle du serveur : copie abîmée" }
                default { "le site n'a pas répondu ($($_.Exception.Message))" }
            }
            throw "Les copies sont sur le disque, mais $raison."
        }
        Ecrire "Le site a enregistré la copie de $derniere."
    }

    foreach ($n in $locales) {
        if (-not $garder.Contains($n)) {
            Remove-Item -LiteralPath (Join-Path $copies $n), (Join-Path $copies "$n.sha256") `
                -Force -ErrorAction SilentlyContinue
            Ecrire "Ancienne copie effacée (règle de conservation) : $n"
        }
    }
    Get-ChildItem -LiteralPath $copies -Filter "*.part" | Remove-Item -Force

    Ecrire "Terminé : $nouvelles nouvelle(s) copie(s), $(@($locales | Where-Object { $garder.Contains($_) }).Count) copie(s) sur le disque."
    exit 0
} catch {
    Ecrire "ÉCHEC : $($_.Exception.Message)"
    Ecrire "Si l'échec se répète, prévenez le mainteneur du site (voir LISEZMOI.md)."
    exit 1
}
