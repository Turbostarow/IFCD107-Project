# Sesión 1 · Pregunta 3 — Seguridad, Amenazas y Decisiones Previas

**Base incorporada:** [01 — Diseño y arquitectura](01-diseno-arquitectura.md) y [02 — Requisitos y backlog](02-requisitos-backlog.md).

---

## 1. Activos críticos

| Activo | Ubicación | Impacto si se compromete |
|---|---|---|
| **Tokens OIDC (`access_token`, `refresh_token`, `id_token`) y secreto de cliente BFF** | Redis (sesiones BFF) y variables de entorno del servidor | Suplantación de usuarios y acceso no autorizado a la API FastAPI. |
| **Cookie de sesión opaca** | Navegador (`HttpOnly`) ↔ Redis | Secuestro de sesión mientras la cookie siga vigente. |
| **Claves de firma JWKS / secretos TOTP / credenciales** | Keycloak + BD de identidad (volumen externo) | Emisión fraudulenta de JWT o evasión de MFA. |
| **Datasets CSV y artefactos de modelos (pipeline + manifiesto)** | Volumen externo de archivos + PostgreSQL | Filtración de datos, manipulación de predicciones o ejecución de código por deserialización insegura. |
| **Metadatos, propiedad (`owner_id`) y experimentos** | PostgreSQL aplicación (volumen externo) | Alteración de autoría o lectura de métricas/experimentos ajenos. |
| **Capacidad de cómputo (CPU/RAM) y cola RQ** | Contenedores Python/Worker RQ y Redis | Denegación de servicio (DoS) que impida entrenar o predecir al resto del curso. |

---

## 2. Límites de confianza (Trust Boundaries)

1. **Límite B1 (Exterior ↔ Proxy HTTPS):** tráfico no confiable desde el navegador frente a la red interna de Docker Compose. Solo el Proxy HTTPS expone puertos al host.
2. **Límite B2 (Proxy HTTPS ↔ Keycloak / Aplicación Python):** separación entre el canal de identidad (login OIDC + PKCE + TOTP) y la lógica de aplicación. El navegador nunca cruza este límite con un JWT.
3. **Límite B3 (BFF/Jinja2 ↔ FastAPI API protegida):** las vistas web usan sesión en servidor (cookie opaca → recuperación de token en Redis); los clientes API presentan JWT Bearer validado en firma, `iss`, `aud` y `exp`.
4. **Límite B4 (Aplicación/API ↔ Worker RQ y Volumen de archivos):** frontera de ejecución de código ML y lectura/escritura de CSV y artefactos serializados.
5. **Límite B5 (Aplicación/Worker ↔ PostgreSQL y Redis):** frontera de persistencia; las consultas deben filtrar siempre por `owner_id` o rol verificado antes de devolver datos.

---

## 3. Análisis de las cinco amenazas concretas y controles comprobables

### Amenaza 1: Acceso a recursos ajenos (IDOR / BOLA)
- **Escenario:** Un `analista` o `lector` modifica un parámetro de ruta (`/api/datasets/{id}`, `/api/experiments/{id}`, `/api/models/{id}/predict`) para leer, entrenar o borrar un recurso cuyo `owner_id` pertenece a otro usuario.
- **Controles comprobables:**
  1. Toda consulta de negocio pasa por una función centralizada de autorización (`assert_can_read`, `assert_can_write`) que verifica `resource.owner_id == user.sub`, `is_published` (solo lectura/predicción para `lector`) o rol `administrador`.
  2. Uso de identificadores UUIDv4 no secuenciales para datasets, experimentos y modelos.
  3. **Prueba verificable:** test de integración automatizado donde `analista_B` intenta consultar/entrenar/borrar un recurso de `analista_A` y obtiene siempre `403 Forbidden`.

### Amenaza 2: Fichero malicioso (CSV / Path Traversal / Deserialización)
- **Escenario:** Un atacante sube un fichero que no es CSV, incluye secuencias `../` en el nombre, contiene fórmulas peligrosas (`=CMD|...`), excede memoria al parsear, o altera el archivo del modelo serializado para explotar `pickle`/`joblib`.
- **Controles comprobables:**
  1. Ignorar el nombre original del fichero en disco: generar ruta interna exclusivamente con `uuid4().hex + ".csv"` y verificar `Path.resolve().is_relative_to(BASE_STORAGE_DIR)`.
  2. Validar tamaño máximo antes de persistir, decodificación estricta UTF-8, extensión `.csv` y lectura con `pandas.read_csv(..., nrows=...)` o validación por chunks.
  3. En exportaciones CSV (si existieran), neutralizar celdas que inicien por `=`, `+`, `-`, `@`.
  4. Registrar en `manifest.json` el hash **SHA-256** del artefacto del pipeline y verificar la integridad del hash antes de cargarlo en memoria para predicción (además de mantener el volumen de artefactos no accesible directamente desde el navegador).
  5. **Prueba verificable:** subir un binario renombrado a `.csv`, un nombre `../../evil.csv` y un artefacto con hash alterado; comprobar rechazo `422` y fallo seguro de carga sin ejecución.

### Amenaza 3: Fuga de tokens (XSS, navegador, logs, respuestas de error)
- **Escenario:** Un JWT (`access_token` / `refresh_token`) queda accesible en JavaScript (`localStorage`, cookie sin `HttpOnly`, HTML renderizado), se imprime en logs HTTP o se filtra en trazas de error.
- **Controles comprobables:**
  1. **BFF estricto:** los tokens viven únicamente en Redis asociados a un ID de sesión aleatorio criptográfico (`secrets.token_urlsafe(32)`). El navegador solo recibe cookie `HttpOnly; Secure; SameSite=Lax`.
  2. Autoescape activado en Jinja2 (comportamiento por defecto) + cabecera `Content-Security-Policy` restrictiva en Proxy/FastAPI.
  3. Filtro de redacción en logger para enmascarar `Authorization`, `Cookie`, `access_token` y `refresh_token`; manejadores globales de excepciones en FastAPI que ocultan stack traces al cliente.
  4. **Prueba verificable:** inspeccionar respuestas HTML y JSON tras login comprobando ausencia total de `eyJ...` (prefijo JWT) en respuestas al navegador y presencia de flags `HttpOnly; Secure; SameSite=Lax` en `Set-Cookie`.

### Amenaza 4: Agotamiento de recursos (DoS por archivo, cola o modelo)
- **Escenario:** Un usuario sube un CSV cercano al límite con miles de columnas categóricas de alta cardinalidad o lanza múltiples entrenamientos pesados (`MLPRegressor`, `SVR`) bloqueando al Worker RQ y saturando RAM/CPU.
- **Controles comprobables:**
  1. Límite de cuerpo HTTP (`client_max_body_size` / equivalente en Proxy) + validación de **10 MB**, **50.000 filas** y **100 columnas**.
  2. Preprocesado acotado en `Pipeline`: `OneHotEncoder(max_categories=50, handle_unknown="ignore")` y `max_iter` acotado en `MLPRegressor` / `SVR`.
  3. Límite de **2 trabajos activos por usuario** consultado antes de encolar en RQ + `job_timeout=120` en Worker RQ + límites `mem_limit` / `cpus` en `docker-compose.yml`.
  4. **Prueba verificable:** prueba con archivo >10 MB (`413`), tercera petición simultánea (`429`) y simulación de timeout en RQ pasando el experimento a `failed`.

### Amenaza 5: Suplantación (JWT manipulado, CSRF, secuestro de sesión, omisión MFA)
- **Escenario:** Un cliente envía un JWT con `alg=none`, firma inválida, emisor/audiencia distinta o expirado; fuerza un POST desde otro sitio (CSRF); o accede con una cuenta sin MFA activado.
- **Controles comprobables:**
  1. Validación estricta de JWT en FastAPI mediante PyJWT/Authlib contra JWKS de Keycloak: lista blanca de algoritmos (`["RS256"]`), verificación obligatoria de `signature`, `iss`, `aud` y `exp` (sin `verify_signature=False` en ningún entorno).
  2. Flujo OIDC con **PKCE (`S256`)**, `state` y `nonce` verificados en Redis durante el callback.
  3. Token anti-CSRF en formularios Jinja2 + `SameSite=Lax` en cookie opaca; al cerrar sesión se revoca la sesión en Redis y se ejecuta logout OIDC en Keycloak.
  4. Política obligatoria de **TOTP (`Configure OTP` requerido)** en el Realm de Keycloak, verificando el claim `amr` o la configuración obligatoria del realm en pruebas.
  5. **Prueba verificable:** enviar a FastAPI un JWT manipulado, expirado o de otra audiencia (`401`); enviar POST en UI sin token CSRF (`403`); intentar login con usuario sin TOTP (Keycloak obliga a configurarlo antes de emitir token).

---

## 4. Decisiones que debemos tomar antes de programar

Antes de escribir código de aplicación en las sesiones 2–15, el equipo debe cerrar estas 6 decisiones:

1. **Política exacta de visibilidad para el rol `lector`:** ¿el `lector` ve únicamente modelos/experimentos marcados explícitamente como `is_published = true` por un `analista`/`administrador`, o existen "proyectos/grupos" compartidos? *(Recomendación MVP: flag booleano `is_published` en modelos y sus experimentos asociados).*
2. **Mapeo de roles entre Keycloak y FastAPI:** decidir si los roles (`lector`, `analista`, `administrador`) vienen en `realm_access.roles` o en `resource_access.<client_id>.roles`, y fijar un único `client_id` / `audience` (`aud`) en el Realm exportado.
3. **Topología de URLs y TLS en Docker Compose (Proxy HTTPS + Keycloak):** decidir el dominio local único (p. ej. `https://localhost` con Proxy HTTPS en Caddy o Nginx + certificado autofirmado/mkcert) y cómo resolver el `iss` externo (`https://localhost/auth/...`) vs. descarga interna de JWKS (`http://keycloak:8080/...`) para evitar errores de `iss` mismatch en OIDC.
4. **Formato de serialización del pipeline y manifiesto:** confirmar `joblib` junto con `manifest.json` (versiones de `scikit-learn` y Python, columnas de entrada, métricas y `sha256` del `.joblib`) y prohibir cargar cualquier archivo sin verificar su `sha256`.
5. **Mecanismo CSRF en el BFF Jinja2:** elegir un token CSRF ligado a la sesión opaca en Redis (inyectado en formularios HTML y validado en cada `POST`/`DELETE` del BFF) y confirmar que la API pura (`/api/...`) con Bearer JWT no usa cookies.
6. **Límites numéricos definitivos del curso:** confirmar los valores por defecto del MVP (10 MB, 50.000 filas, 100 columnas, 2 jobs concurrentes/analista, 120 s timeout RQ, 100 filas por predicción batch) y externalizarlos en variables de entorno `.env.example`.
