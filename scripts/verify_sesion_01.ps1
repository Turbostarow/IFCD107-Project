$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$docsDir = Join-Path $repoRoot "docs\sesion-01"

$requiredFiles = @(
    (Join-Path $repoRoot ".gitignore"),
    (Join-Path $repoRoot "README.md"),
    (Join-Path $docsDir "01-diseno-arquitectura.md"),
    (Join-Path $docsDir "02-requisitos-backlog.md"),
    (Join-Path $docsDir "03-seguridad-amenazas.md"),
    (Join-Path $docsDir "04-revision-y-dod.md")
)

$failures = 0

Write-Output "=== Verificacion de entregables Sesion 1 ==="
foreach ($file in $requiredFiles) {
    if (Test-Path $file) {
        Write-Output "[OK] Existe: $($file.Replace($repoRoot + '\', ''))"
    } else {
        Write-Output "[FAIL] Falta: $file"
        $failures++
    }
}

$archContent = Get-Content -Raw -Encoding UTF8 (Join-Path $docsDir "01-diseno-arquitectura.md")
$backlogContent = Get-Content -Raw -Encoding UTF8 (Join-Path $docsDir "02-requisitos-backlog.md")
$secContent = Get-Content -Raw -Encoding UTF8 (Join-Path $docsDir "03-seguridad-amenazas.md")
$revContent = Get-Content -Raw -Encoding UTF8 (Join-Path $docsDir "04-revision-y-dod.md")

Write-Output ""
Write-Output "=== Criterio: Diagrama distingue navegador, API, identidad y almacenamiento ==="
foreach ($zone in @("Navegador", "Identidad", "API", "Almacenamiento")) {
    if ($archContent -match $zone) {
        Write-Output "[OK] Zona presente en diseno: $zone"
    } else {
        Write-Output "[FAIL] Falta zona en diseno: $zone"
        $failures++
    }
}

Write-Output ""
Write-Output "=== Criterio: Backlog contiene 5 funciones de negocio y 3 roles ==="
foreach ($item in @("CSV", "Entrenamiento", "tricas y residuos", "Modelo registrado", "Predicci", "lector", "analista", "administrador")) {
    if ($backlogContent -match $item) {
        Write-Output "[OK] Elemento presente en backlog: $item"
    } else {
        Write-Output "[FAIL] Falta elemento en backlog: $item"
        $failures++
    }
}

Write-Output ""
Write-Output "=== Criterio: Historias HU-01..HU-07 con responsable, resultado observable y Given/When/Then ==="
$huCount = ([regex]::Matches($backlogContent, "### HU-0[1-7]")).Count
$respCount = ([regex]::Matches($backlogContent, "\*\*Responsable:\*\*")).Count
$obsCount = ([regex]::Matches($backlogContent, "\*\*Resultado observable:\*\*")).Count
$givenCount = ([regex]::Matches($backlogContent, "\*\*Given\*\*")).Count
$whenCount = ([regex]::Matches($backlogContent, "\*\*When\*\*")).Count
$thenCount = ([regex]::Matches($backlogContent, "\*\*Then\*\*")).Count

Write-Output "Historias: $huCount | Responsables: $respCount | Resultados observables: $obsCount | Given/When/Then: $givenCount/$whenCount/$thenCount"
if ($huCount -eq 7 -and $respCount -eq 7 -and $obsCount -eq 7 -and $givenCount -ge 7 -and $whenCount -ge 7 -and $thenCount -ge 7) {
    Write-Output "[OK] Todas las historias tienen responsable, resultado observable y Given/When/Then"
} else {
    Write-Output "[FAIL] Conteo incompleto en historias de usuario"
    $failures++
}

Write-Output ""
Write-Output "=== Comprobacion de seguridad: 5 amenazas y ausencia de secretos ==="
foreach ($threat in @("Acceso a recursos ajenos", "Fichero malicioso", "Fuga de tokens", "Agotamiento de recursos", "Suplantaci")) {
    if ($secContent -match $threat) {
        Write-Output "[OK] Amenaza documentada: $threat"
    } else {
        Write-Output "[FAIL] Falta amenaza: $threat"
        $failures++
    }
}

$allText = $archContent + "`n" + $backlogContent + "`n" + $secContent + "`n" + $revContent
if ($allText -match "BEGIN PRIVATE KEY|eyJ[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{20,}") {
    Write-Output "[FAIL] Detectado posible secreto o token real en documentacion"
    $failures++
} else {
    Write-Output "[OK] Sin secretos ni tokens reales en los archivos de Sesion 1"
}

Write-Output ""
Write-Output "Resultado final: $failures fallos"
if ($failures -gt 0) { exit 1 }
