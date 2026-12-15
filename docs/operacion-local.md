# Operación local y endurecimiento

## Arranque

1. Copiar `.env.example` a `.env` y sustituir todos los marcadores `CAMBIAR_`.
2. Ejecutar `docker compose --profile full up -d --build`.
3. Comprobar `docker compose ps` y los endpoints `/health/live` y `/health/ready`.
4. Acceder por `https://localhost:8443` y aceptar el certificado interno de desarrollo.

## Reglas

- `.env`, claves y certificados no se guardan en Git.
- PostgreSQL y Redis no publican puertos al host.
- El proxy añade HSTS, CSP, `X-Frame-Options` y `X-Content-Type-Options`.
- Antes de publicar en Internet se debe sustituir `tls internal` por un certificado válido y revisar secretos, backups y límites del proveedor.
