# Sesión 1 · Pregunta 4 — Revisión de Viabilidad (15 Sesiones) y Definición de Terminado

**Base revisada:** Imagen de arquitectura (*45 horas · 15 sesiones de 3 horas*) + [01 — Diseño](01-diseno-arquitectura.md) + [02 — Requisitos](02-requisitos-backlog.md) + [03 — Seguridad](03-seguridad-amenazas.md).  
**Restricción:** No introducir funcionalidades nuevas; detectar dependencias bloqueantes, priorizar correcciones y fijar la Definición de Terminado (DoD).

---

## 1. Dependencias que amenazan terminar en 15 sesiones

Al contrastar el diagrama de bloques de 15 sesiones (`1–4 Datos y arquitectura`, `5–8 Modelos y evaluación`, `9–11 Trabajos, API e interfaz`, `12–13 OIDC, JWT y MFA`, `14–15 Despliegue y validación`) con los requisitos y controles de seguridad, aparecen **5 dependencias críticas**:

| # | Dependencia detectada | Por qué pone en riesgo las 15 sesiones |
|---|---|---|
| **D1** | **Identidad y `owner_id` pospuestos hasta sesiones 12–13** | La propiedad de datasets, experimentos y modelos (`owner_id`) se implementa en sesiones 1–4 y 9–11, pero Keycloak/OIDC/JWT aparece en sesiones 12–13. Si el código inicial no abstrae un objeto `CurrentUser(sub, roles)` desde la sesión 2–3, en la sesión 12 habrá que reescribir modelos de BD, rutas, formularios y tests. |
| **D2** | **Desajuste de URL/emisor (`iss`) entre Proxy HTTPS, Keycloak y FastAPI** | El navegador accede a Keycloak vía Proxy HTTPS (`https://...`), mientras la App Python consulta JWKS por la red interna de Docker (`http://keycloak:8080`). Sin configurar `KC_HOSTNAME` / `X-Forwarded-*` y la separación `iss` vs `jwks_uri` desde el inicio de infraestructura, sesiones 12–15 se consumen depurando errores `Invalid issuer` o bucles de redirección. |
| **D3** | **Explosión de complejidad por los 11 estimadores scikit-learn** | Implementar formularios, validaciones o lógica distinta para cada uno de los 11 estimadores (lineales, árboles, KNN, SVR, MLP) puede consumir más de las 4 sesiones asignadas al bloque `5–8`, dejando sin tiempo al bloque `9–11` (RQ, API y Jinja2). |
| **D4** | **Doble puerta de entrada (Jinja2/BFF vs. FastAPI API) duplicando lógica** | Si las rutas web Jinja2 y los endpoints JSON de FastAPI implementan validaciones, subida de CSV o control de propiedad por separado, cualquier cambio de seguridad o límites habrá que hacerlo dos veces y aparecerán inconsistencias. |
| **D5** | **Volumen compartido y sincronización PostgreSQL ↔ Worker RQ ↔ Archivos** | Si App y Worker RQ no comparten exactamente la misma ruta montada del volumen de archivos y el mismo esquema de migraciones desde las sesiones 3–4, el registro de modelos y la predicción fallarán al integrarlos en las sesiones 9–11. |

---

## 2. Lista priorizada de correcciones (sin añadir funcionalidades)

### Prioridad P0 — Críticas (Resolver en Sesiones 2–4 antes de construir lógica)
1. **Contrato temprano de identidad (`CurrentUser`) + columna `owner_id` desde el día 1:** definir en sesión 2 una dependencia `get_current_user` que devuelva `(sub, roles)` usando un usuario/cabecera de desarrollo en local (bloqueado en producción) mientras llega Keycloak en sesión 12. Así todas las tablas y servicios nacen con `owner_id` y RBAC reales.
2. **Unificar dominio y capa de servicios para BFF (Jinja2) y API (FastAPI):** prohibir lógica de negocio o SQL directo dentro de los routers HTML o JSON. Ambos llaman a los mismos servicios (`dataset_service`, `training_service`, `model_service`, `prediction_service`) y comparten la misma política de autorización y límites.
3. **Esqueleto temprano de `docker-compose.yml` con volúmenes y variables compartidas:** fijar desde sesión 2–3 los servicios base (PostgreSQL, Redis, App, Worker, Proxy y Keycloak en perfil o arranque temprano) con la misma ruta de volumen de CSV/artefactos y configuración explícita de `KC_HOSTNAME` / `OIDC_JWKS_URL`.

### Prioridad P1 — Altas (Resolver en Sesiones 5–8 para proteger el cronograma)
4. **Registro declarativo único para los 11 estimadores:** crear un diccionario/catálogo único `ESTIMATOR_REGISTRY` que mapee cada clave (`ridge`, `random_forest`, `svr`, `mlp`, etc.) a la clase scikit-learn con hiperparámetros seguros por defecto y el mismo `ColumnTransformer` + `Pipeline`. La UI y la API leen esa única lista; cero `if/elif` repetidos por estimador.
5. **Revisión de esquema de artefacto + manifiesto atómico:** el Worker RQ escribe primero el `.joblib` temporal, genera el `manifest.json` con el `sha256`, mueve/persiste en el volumen y solo entonces marca el experimento como `finished` en PostgreSQL.

### Prioridad P2 — Medias (Resolver en Sesiones 9–13 para evitar retrabajo)
6. **Realm de Keycloak exportado como código (`realm-export.json`):** versionar la configuración del realm (roles `lector`, `analista`, `administrador`, flujo TOTP obligatorio, cliente OIDC+PKCE) para evitar configuraciones manuales irreproducibles en sesiones 12–15.
7. **Pruebas de humo automatizadas por bloque:** al cierre de cada bloque (sesión 4, 8, 11, 13, 15) ejecutar un smoke test automatizado del flujo acumulado en lugar de dejar toda la validación para las sesiones 14–15.

---

## 3. Definición de Terminado (Definition of Done · DoD)

### A. DoD por cada sesión / historia de usuario
Una historia o entregable de sesión se considera **terminado** únicamente cuando cumple todos estos puntos:
1. **Alcance y criterios:** cumple todos los criterios `Given/When/Then` aplicables, tiene responsable asignado y resultado observable demostrable.
2. **Seguridad y permisos:** verifica autenticación, rol (`lector`, `analista`, `administrador`) y propiedad (`owner_id`); no expone JWT al navegador ni secretos en código, `.env` versionados o logs.
3. **Límites y errores:** respeta los límites de recursos configurados y devuelve mensajes comprensibles sin trazas internas.
4. **Calidad y código limpio:** sin lógica duplicada entre Jinja2 y API; configuración parametrizada por variables de entorno.
5. **Evidencia ejecutable:** existe al menos una prueba o comando ejecutado tras el último cambio con salida registrada sin secretos y un commit pequeño y descriptivo en Git.

### B. DoD final del proyecto (Cierre en Sesión 15)
1. **Despliegue completo:** `docker compose up --build` levanta Proxy HTTPS, Keycloak (+ BD identidad), PostgreSQL aplicación, Redis, Aplicación Python y Worker RQ sin intervención manual ni pérdida de datos tras reinicio (volúmenes externos).
2. **Flujo E2E verificado:** se ejecuta de principio a fin `CSV -> entrenamiento asíncrono (11 estimadores) -> métricas (R², RMSE, MAE) y residuos -> modelo registrado (pipeline + manifiesto SHA-256) -> predicción`.
3. **Autenticación y MFA activos:** el acceso web exige contraseña + TOTP en Keycloak, el navegador solo mantiene cookie opaca (sin JWT) y la API rechaza tokens inválidos/expirados/de otra audiencia (`401`) y accesos cruzados (`403`).
4. **Cobertura de verificación:** suite de pruebas automatizadas pasando (unidad + integración RBAC/IDOR + validación CSV/límites + smoke E2E) con evidencia guardada sin secretos.
