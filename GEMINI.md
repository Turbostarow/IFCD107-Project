---
description: Reglas obligatorias de arquitectura y seguridad del proyecto IFCD107-Project
---

# Reglas del proyecto (IFCD107-Project)

Todas las sesiones y sub-sesiones de este proyecto deben respetar obligatoriamente estas reglas:

1. **Hecha con Python:** La aplicación web, la API, el BFF y los workers de Machine Learning se desarrollan en Python (`FastAPI`, `Jinja2`, `scikit-learn`, `Redis/RQ`).
2. **BBDD de seguridad independiente de la BBDD de modelos/aplicación:** La base de datos de identidad (usuarios, credenciales, secretos TOTP y configuración de Keycloak) debe estar completamente separada de la base de datos PostgreSQL de la aplicación (datasets, experimentos, modelos y propietarios), cada una con su propio volumen externo.
3. **Securizada con contraseña + MFA + Keycloak:** Autenticación obligatoria mediante **Keycloak** (OIDC + PKCE y JWKS) con **contraseña + TOTP (MFA obligatorio)**. El navegador solo conserva una cookie de sesión opaca (`HttpOnly`); el backend (BFF + Redis) conserva los tokens y no se exponen JWT al navegador.
4. **Desplegada con Docker (Docker Engine / Docker Compose):** Todo el sistema (Proxy HTTPS, Keycloak, BD de identidad, Aplicación Python, Worker RQ, Redis, PostgreSQL de aplicación y volumen de CSV/artefactos) debe desplegarse y ejecutarse mediante Docker Engine / `docker compose` en red interna con volúmenes externos persistentes.
5. **Parte de login de usuario:** La aplicación parte del flujo de login de usuario autenticado (con roles `lector`, `analista` y `administrador`) como puerta de entrada obligatoria antes de operar sobre datasets, entrenamientos, métricas, modelos o predicciones.
