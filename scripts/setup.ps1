param(
    [string]$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")),
    [switch]$Overwrite
)

$ErrorActionPreference = "Stop"
$envPath = Join-Path $ProjectRoot ".env"

if ((Test-Path $envPath) -and -not $Overwrite) {
    throw "Ya existe .env. Usa -Overwrite solo si quieres regenerarlo."
}

function New-Secret([int]$Bytes = 32) {
    $buffer = New-Object byte[] $Bytes
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($buffer)
    return [Convert]::ToBase64String($buffer).Replace('+','-').Replace('/','_').TrimEnd('=')
}

function Get-Hash([string]$Value) {
    $sha = [Security.Cryptography.SHA256]::Create()
    return ([BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($Value)))).Replace('-','').ToLowerInvariant()
}

$users = @(
    @{ Role = "lector"; Username = "lector" },
    @{ Role = "analista"; Username = "analista" },
    @{ Role = "administrador"; Username = "administrador" }
)
$credentials = @()
foreach ($user in $users) {
    $password = New-Secret 18
    $credentials += "{0}: {1} / {2}" -f $user.Role, $user.Username, $password
    $user.PasswordHash = Get-Hash $password
}

$content = @"
APP_ENV=development
APP_NAME=IFCD107 Regresion Segura
WEB_PORT=8085
POSTGRES_DB=ifcd107_app
POSTGRES_USER=ifcd107_user
POSTGRES_PASSWORD=$(New-Secret 24)
DATABASE_URL=postgresql+psycopg://ifcd107_user:REPLACE_DB_PASSWORD@db:5432/ifcd107_app
REDIS_URL=redis://redis:6379/0
RQ_QUEUE_NAME=training
STORAGE_ROOT=/app/storage
MAX_CSV_BYTES=10485760
MAX_CSV_ROWS=50000
MAX_CSV_COLS=100
RQ_JOB_TIMEOUT_SECONDS=120
DEV_USERNAME=analyst
DEV_PASSWORD_HASH=
DEV_LECTOR_USERNAME=$($users[0].Username)
DEV_LECTOR_PASSWORD_HASH=$($users[0].PasswordHash)
DEV_ANALISTA_USERNAME=$($users[1].Username)
DEV_ANALISTA_PASSWORD_HASH=$($users[1].PasswordHash)
DEV_ADMINISTRADOR_USERNAME=$($users[2].Username)
DEV_ADMINISTRADOR_PASSWORD_HASH=$($users[2].PasswordHash)
SESSION_SECRET=$(New-Secret 32)
KEYCLOAK_DB=keycloak
KEYCLOAK_DB_USER=keycloak_user
KEYCLOAK_DB_PASSWORD=$(New-Secret 24)
KEYCLOAK_ADMIN=admin_local
KEYCLOAK_ADMIN_PASSWORD=$(New-Secret 24)
OIDC_ISSUER_URL=http://keycloak:8080/realms/ifcd107
OIDC_CLIENT_ID=ifcd107-web
OIDC_CLIENT_SECRET=$(New-Secret 32)
OIDC_AUDIENCE=ifcd107-api
"@
$dbPassword = ($content | Select-String '^POSTGRES_PASSWORD=').Line.Split('=',2)[1]
$content = $content.Replace('REPLACE_DB_PASSWORD', $dbPassword)
[IO.File]::WriteAllText($envPath, $content, [Text.UTF8Encoding]::new($false))

Write-Host "Se ha creado $envPath"
Write-Host "Guarda estas credenciales; las contraseñas no se pueden recuperar desde .env:"
$credentials | ForEach-Object { Write-Host $_ }
Write-Host "El archivo .env está ignorado por Git."
