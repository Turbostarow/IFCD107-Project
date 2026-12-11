# IFCD107-Project

Aplicación web y API de **regresión supervisada** con cola de trabajos asíncrona y autenticación **MFA obligatoria**, diseñada como proyecto guiado de **45 horas (15 sesiones de 3 horas)**.

## Stack tecnológico

- **Interfaz web y backend:** Python, FastAPI, Jinja2 (patrón BFF con sesión en servidor)
- **Machine Learning:** scikit-learn (pipeline de preparación + 11 estimadores de regresión)
- **Cola asíncrona y sesiones:** Redis + RQ (Worker RQ)
- **Persistencia:** PostgreSQL (datasets, experimentos, modelos, propietario) + volúmenes de archivos (CSV, pipeline serializado y manifiesto)
- **Identidad y acceso:** Keycloak (OIDC + PKCE, JWKS, contraseña + TOTP MFA obligatorio)
- **Infraestructura:** Proxy HTTPS + Docker Compose en red interna

## Funciones de negocio y roles

1. **CSV:** carga, validación y registro de datasets tabulares con propietario.
2. **Entrenamiento:** encolado en Redis/RQ y ejecución de pipeline con 11 estimadores scikit-learn (lineales, árboles, KNN, SVR, MLP).
3. **Métricas y residuos:** cálculo y visualización de $R^2$, RMSE, MAE y análisis de residuos.
4. **Modelo registrado:** persistencia del pipeline completo, manifiesto y metadatos en PostgreSQL.
5. **Predicción:** inferencia numérica mediante interfaz web y API protegida.

**Roles:** `lector`, `analista` y `administrador`.

## Plan de 15 sesiones (45 horas)

| Sesiones | Bloque | Foco |
|---|---|---|
| **1–4** | Datos y arquitectura | Diseño, requisitos, seguridad, base de proyecto, PostgreSQL y gestión de CSV |
| **5–8** | Modelos y evaluación | Pipeline scikit-learn, 11 estimadores, métricas ($R^2$, RMSE, MAE) y residuos |
| **9–11** | Trabajos, API e interfaz | Redis/RQ, Worker asíncrono, FastAPI protegida, Jinja2 y BFF |
| **12–13** | OIDC, JWT y MFA | Keycloak, OIDC + PKCE, validación JWT/JWKS y TOTP obligatorio |
| **14–15** | Despliegue y validación | Proxy HTTPS, Docker Compose completo, pruebas integrales y cierre |

## Documentación por sesión

- **Sesión 1 — Diseño, requisitos, seguridad, revisión y evidencia:**
  - [01 — Diseño y arquitectura](docs/sesion-01/01-diseno-arquitectura.md)
  - [02 — Requisitos y backlog (Given/When/Then)](docs/sesion-01/02-requisitos-backlog.md)
  - [03 — Seguridad, amenazas y decisiones previas](docs/sesion-01/03-seguridad-amenazas.md)
  - [04 — Revisión de viabilidad (15 sesiones) y DoD](docs/sesion-01/04-revision-y-dod.md)
  - [Evidencia y cierre de Sesión 1](docs/sesion-01/evidencia-cierre.md)
