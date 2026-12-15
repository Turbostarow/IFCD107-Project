# IFCD107-Project

Aplicación web y API de **regresión supervisada** con cola de trabajos asíncrona y autenticación **MFA obligatoria**, diseñada como proyecto guiado de **45 horas (15 sesiones de 3 horas)**.

## Stack tecnológico

- **Interfaz web y backend:** Python 3.12, FastAPI, Jinja2 (patrón BFF con sesión en servidor)
- **Machine Learning:** scikit-learn (pipeline de preparación + 11 estimadores de regresión: `DummyRegressor`, `LinearRegression`, `Ridge`, `Lasso`, `ElasticNet`, `DecisionTreeRegressor`, `RandomForestRegressor`, `GradientBoostingRegressor`, `KNeighborsRegressor`, `SVR` y `MLPRegressor`)
- **Cola asíncrona y sesiones:** Redis + RQ (Worker RQ)
- **Persistencia:** PostgreSQL de aplicación (datasets, experimentos, modelos, `owner_sub`) + base de identidad independiente para Keycloak + volúmenes persistentes
- **Identidad y acceso:** Keycloak (OIDC + PKCE, JWKS, contraseña + TOTP MFA obligatorio) — activable en Sesiones 12–13
- **Infraestructura:** Docker Engine / Docker Compose en red interna + Proxy HTTPS (activable en Sesión 14)

## Estructura del proyecto

```text
app/            # FastAPI, Jinja2, rutas, servicios, repositorios y modelos ORM
worker/         # Arranque del trabajador RQ
migrations/     # Migraciones Alembic (esquema PostgreSQL sin credenciales)
tests/          # Pruebas automatizadas (pytest)
data/examples/  # Datasets sintéticos de ejemplo (Sesión 3)
docs/           # Documentación y evidencias por sesión
scripts/        # Scripts de verificación
```

## Arranque desde una copia limpia (PowerShell + Docker)

1. **Entrar en la carpeta del proyecto y crear `.env` local (sin subirlo a Git):**

   ```powershell
   cd C:\Users\Alumno\Desktop\IFCD107-Project
   Copy-Item .env.example .env
   ```

   Edita `.env` si necesitas ajustar contraseñas locales o el puerto `WEB_PORT` (por defecto `8085`, elegido para no colisionar con otros laboratorios locales).

2. **Construir y levantar el entorno base (`db`, `redis`, `migrate`, `web`, `worker`):**

   ```powershell
   docker compose up -d --build
   ```

3. **Comprobar estado, página web y healthchecks:**

   - Página web inicial (pantalla de login preparada + estado): [http://localhost:8085](http://localhost:8085)
   - Liveness: [http://localhost:8085/health/live](http://localhost:8085/health/live)
   - Readiness: [http://localhost:8085/health/ready](http://localhost:8085/health/ready)

   ```powershell
   docker compose ps
   Invoke-RestMethod http://localhost:8085/health/live
   Invoke-RestMethod http://localhost:8085/health/ready
   ```

4. **Ejecutar pruebas automatizadas dentro del contenedor:**

   ```powershell
   docker compose exec web pytest -v
   ```

5. **Ejecutar migraciones de forma idempotente (sin borrar datos persistentes):**

   ```powershell
   docker compose run --rm migrate
   ```

6. **Diagnóstico rápido si falla `readiness` (`503`):**

   ```powershell
   docker compose logs --tail=50 web db redis
   ```

## Documentación por sesión

- [Validación integral y entrega](docs/validacion-final.md)

- **Sesión 1 — Diseño, requisitos, seguridad, revisión y evidencia:**
  - [01 — Diseño y arquitectura](docs/sesion-01/01-diseno-arquitectura.md)
  - [02 — Requisitos y backlog (Given/When/Then)](docs/sesion-01/02-requisitos-backlog.md)
  - [03 — Seguridad, amenazas y decisiones previas](docs/sesion-01/03-seguridad-amenazas.md)
  - [04 — Revisión de viabilidad (15 sesiones) y DoD](docs/sesion-01/04-revision-y-dod.md)
  - [Evidencia y cierre de Sesión 1](docs/sesion-01/evidencia-cierre.md)
- **Sesión 2 — Entorno reproducible y esqueleto Docker:**
  - [01 — Diseño de estructura, Docker y migración](docs/sesion-02/01-estructura-docker-persistencia.md)
  - [Evidencia y cierre de Sesión 2](docs/sesion-02/evidencia-cierre.md)
