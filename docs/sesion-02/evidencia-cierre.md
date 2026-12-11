# Sesión 2 · Evidencia y Cierre

**Fecha:** 2026-12-11  
**Alcance:** Entorno reproducible en Docker Compose, esqueleto FastAPI/Jinja2, Worker RQ, PostgreSQL + Redis sin colisión de puertos, migración Alembic `0001_initial_schema` y pruebas de `live`/`ready`.

---

## 1. Criterios de aceptación

| Criterio | Estado | Evidencia ejecutada |
|---|---|---|
| Una copia limpia arranca siguiendo el `README`. | **Cumplido** | `docker compose up -d --build` levantó `db`, `redis`, `migrate` (exit 0), `web` (healthy) y `worker` en `127.0.0.1:8085` sin colisionar con el laboratorio existente. |
| `Readiness` falla si no está disponible una dependencia necesaria. | **Cumplido** | Test unitario (`503` sin secretos ante fallo simulado de BD/Redis) y prueba real parando `redis`: `GET /health/ready` devolvió `HTTP_STATUS=503` y tras `docker compose start redis` volvió a `ready`. |
| Las migraciones se ejecutan sin borrar datos persistentes. | **Cumplido** | `docker compose run --rm migrate` es idempotente sobre el volumen `ifcd107_app_pgdata`; `alembic current` confirma `0001_initial_schema (head)`. |

---

## 2. Comandos de prueba y resultados (sin secretos)

### A. Pruebas automatizadas en contenedor (`pytest`)

```powershell
docker compose exec -T web pytest -v
```

**Salida observada (`5 passed`):**

```text
tests/test_health_and_startup.py::test_health_live_returns_alive PASSED  [ 20%]
tests/test_health_and_startup.py::test_health_ready_returns_200_when_dependencies_ok PASSED [ 40%]
tests/test_health_and_startup.py::test_health_ready_returns_503_when_database_unavailable_without_secrets PASSED [ 60%]
tests/test_health_and_startup.py::test_health_ready_returns_503_when_redis_unavailable PASSED [ 80%]
tests/test_health_and_startup.py::test_web_index_renders_login_stub_and_status PASSED [100%]
========================= 5 passed, 1 warning in 2.22s =========================
```

### B. Comprobación HTTP en vivo (`web` en `127.0.0.1:8085`)

- `Invoke-RestMethod http://127.0.0.1:8085/health/live` ➔ `status: alive`, `service: ifcd107-web`
- `Invoke-RestMethod http://127.0.0.1:8085/health/ready` ➔ `status: ready`, `database: ok`, `redis: ok`
- `Invoke-WebRequest http://127.0.0.1:8085/` ➔ HTTP `200` (renderiza portada Jinja2 con entrada de login preparada para Keycloak + MFA)

### C. Simulación real de caída de dependencia y migración idempotente

- Al detener `redis` (`docker compose stop redis`), `GET /health/ready` devolvió `HTTP_STATUS=503`.
- Al arrancar `redis` (`docker compose start redis`), `GET /health/ready` recuperó `{"status":"ready","checks":{"database":"ok","redis":"ok"}}`.
- `docker compose run --rm migrate` + `docker compose exec -T web alembic current` ➔ `0001_initial_schema (head)`.

---

## 3. Resumen de cierre

- **Qué funciona:**
  - Stack Docker reproducible (`web`, `worker`, `db`, `redis`, `migrate`) sin exponer PostgreSQL ni Redis fuera de la red interna y sin colisiones de puertos.
  - Página web visible en `http://localhost:8085` con estado en vivo y puerta de entrada de login preparada.
  - Migración inicial con tablas `datasets`, `experiments` y `registered_models` (`UUID`, `owner_sub`, UTC, sin contraseñas).
  - Servicios `keycloak-db` (BD independiente), `keycloak` y `proxy` preparados en `docker-compose.yml` bajo `profiles`.
- **Qué queda pendiente:**
  - Guardar en Git los cambios de `GEMINI.md` y Sesión 2 (excluyendo `.env`, que está ignorado en `.gitignore`).
  - Activar el perfil `auth` (`keycloak` + `keycloak-db`) y `proxy` en las Sesiones 12–14 según el calendario.
- **Qué se continuará (Sesión 3):**
  - Carga CSV y contrato de datos: dataset sintético reproducible de 2000 viviendas + diccionario, importador con separador/decimal configurables, validación sintáctica/semántica, límites de bytes/filas/columnas, esquemas Pydantic y pruebas negativas (incluyendo path traversal).
