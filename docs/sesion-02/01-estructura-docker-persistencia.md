# Sesión 2 · Diseño de Estructura, Contenedores y Persistencia

**Objetivo observable:** Arrancar una aplicación mínima reproducible con configuración separada del código.  
**Reglas aplicadas:** [GEMINI.md](../../GEMINI.md) (Python, BBDD de seguridad independiente de la de modelos, Keycloak + MFA preparados, Docker Engine / Compose y puerta de entrada por login).

---

## 1. Estructura del proyecto (Pregunta 1)

Se separa explícitamente configuración, rutas, servicios, repositorios y modelos ORM:

| Ruta | Responsabilidad |
|---|---|
| `app/core/config.py` | Carga tipada de variables de entorno (`.env`) sin secretos en código. |
| `app/core/database.py` | Motor SQLAlchemy y fábrica de sesiones hacia la PostgreSQL de aplicación. |
| `app/models/domain.py` | Entidades `Dataset`, `Experiment` y `RegisteredModel` con UUID, `owner_sub`, estados y fechas UTC (sin contraseñas ni credenciales). |
| `app/repositories/health_repository.py` | Sondas de conectividad reales contra PostgreSQL (`SELECT 1`) y Redis (`PING`). |
| `app/services/health_service.py` | Reglas de liveness y readiness sin filtrar URLs de conexión ni trazas internas. |
| `app/routes/health.py` | Endpoints `GET /health/live` (`200`) y `GET /health/ready` (`200` o `503`). |
| `app/routes/web.py` + `app/templates/` | Página inicial Jinja2 con el punto de entrada de login (Keycloak + MFA en Sesión 12) y el estado de dependencias. |
| `worker/main.py` | Trabajador RQ escuchando la cola `training` en Redis sobre la red interna. |
| `migrations/` + `alembic.ini` | Migraciones versionadas de PostgreSQL sin borrar datos persistentes. |
| `tests/` | Pruebas automatizadas de arranque, `live`, `ready` (éxito y fallo sin secretos) y web `/`. |

---

## 2. Contenedores y aislamiento de red/puertos (Pregunta 2)

El archivo `docker-compose.yml` usa el proyecto `ifcd107-regresion` y define:

- **Servicios activos en Sesión 2:**
  - `db` (`postgres:16-alpine`): BD de aplicación con volumen persistente `ifcd107_app_pgdata`, **sin puerto publicado en el anfitrión** y con `healthcheck` (`pg_isready`).
  - `redis` (`redis:7-alpine`): cola RQ y futuras sesiones BFF con volumen `ifcd107_redis_data`, **sin puerto publicado** y con `healthcheck` (`redis-cli ping`).
  - `migrate`: ejecuta `alembic upgrade head` tras `db` saludable y termina.
  - `web`: única puerta publicada en `127.0.0.1:8085->8000` (evita colisiones con los puertos existentes `5000`, `5432`, `5434`, `3001`, `5678`, `8501`, `8502`, `11434`), ejecutando con usuario sin privilegios `appuser` (`uid 10001`).
  - `worker`: misma imagen Python ejecutando `python -m worker.main` con `appuser` y volumen compartido `ifcd107_artifacts_data:/app/storage`.
- **Servicios preparados para Sesiones 12–14 (`profiles: ["auth", "proxy", "full"]`):**
  - `keycloak-db` con su **volumen independiente** `ifcd107_keycloak_pgdata` (regla de separación total respecto a la BD de modelos).
  - `keycloak` y `proxy` (`caddy:2-alpine` en `127.0.0.1:8443:443`).

---

## 3. Esquema inicial y migraciones (Pregunta 3)

La migración `migrations/versions/0001_initial_schema.py` crea tres tablas sin credenciales de usuario:

1. `datasets`: `id` (UUID PK), `owner_sub` (indexado), `name`, `original_filename`, `storage_key` (único), `sha256`, `target_column`, `row_count`, `column_count`, `status`, `schema_json`, `created_at` (UTC), `updated_at` (UTC).
2. `experiments`: `id` (UUID PK), `dataset_id` (FK `datasets.id`), `owner_sub` (indexado), `estimator_key`, `job_id`, `status`, `metrics_json`, `error_message`, `created_at` (UTC), `updated_at` (UTC).
3. `registered_models`: `id` (UUID PK), `experiment_id` (FK `experiments.id`), `owner_sub` (indexado), `name`, `version`, `artifact_key` (único), `manifest_sha256`, `is_published`, `status`, `created_at` (UTC), `updated_at` (UTC).

Las migraciones se aplican con `alembic upgrade head`, preservando los datos almacenados en `ifcd107_app_pgdata`.
