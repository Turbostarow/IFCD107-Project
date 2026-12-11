# Sesión 1 · Pregunta 2 — Requisitos y Backlog

**Base incorporada:** [01 — Diseño y arquitectura](01-diseno-arquitectura.md) (Navegador + BFF Jinja2 + FastAPI JWT + Keycloak MFA + Worker RQ/scikit-learn + PostgreSQL + Redis + CSV/artefactos).

---

## 1. Roles y matriz de propiedad

| Rol | Propiedad y alcance sobre recursos | Funciones permitidas |
|---|---|---|
| **`lector`** | No es propietario de recursos entrenables. Solo accede a datasets, métricas y modelos registrados marcados como compartidos/publicados para lectura o asignados por el proyecto. | Consultar catálogo de datasets compartidos, ver métricas/residuos de experimentos publicados, ver modelos registrados publicados y ejecutar **predicciones** sobre modelos publicados. **Bloqueado** para subir CSV, entrenar o registrar/borrar modelos. |
| **`analista`** | Es **propietario (`owner_id`)** de los datasets, experimentos y modelos que crea. No puede modificar, entrenar ni borrar recursos de otro propietario. | Subir/gestionar sus propios **CSV**, lanzar **entrenamientos** en RQ sobre sus datasets, inspeccionar **métricas y residuos**, **registrar modelos** propios (y opcionalmente publicarlos para `lector`) y ejecutar **predicciones**. |
| **`administrador`** | Supervisión global del sistema sobre recursos, cuotas y estado operativo (la gestión de cuentas y MFA se realiza en Keycloak). | Auditar todos los datasets, experimentos y modelos; gestionar cuotas/límites de recursos; eliminar o archivar recursos bloqueados/huérfanos; consultar salud de cola RQ y registros de auditoría. |

---

## 2. Límites de recursos y errores comprensibles (Obligatorios)

| Recurso / Operación | Límite inicial propuesto (MVP) | Respuesta esperada al exceder o fallar (API + UI) |
|---|---|---|
| **Tamaño de fichero CSV** | Máximo **10 MB** por archivo; extensión `.csv`; codificación UTF-8. | HTTP `413 Payload Too Large` o `422` con mensaje claro: *"El archivo supera el límite de 10 MB"* / *"El archivo debe ser CSV UTF-8 válido"*. |
| **Dimensiones del CSV** | Máximo **50.000 filas** y **100 columnas**; mínimo **20 filas** y **2 columnas** (1 predictor + 1 objetivo). | HTTP `422 Unprocessable Entity`: indica filas/columnas detectadas y el límite permitido. |
| **Columna objetivo** | Debe existir, ser numérica continua y no tener todos los valores nulos. | HTTP `422`: *"La columna objetivo '<nombre>' debe contener valores numéricos válidos"*. |
| **Entrenamiento en Worker RQ** | `job_timeout = 120 s`; máximo **2 trabajos activos simultáneos por analista** y límite de cardinalidad en categóricas (`max_categories=50`). | HTTP `429 Too Many Requests` si supera trabajos activos; si vence el timeout, el experimento pasa a `failed` con mensaje *"El entrenamiento superó el tiempo máximo de 120 s"*. |
| **Predicción** | Máximo **100 registros por petición batch** (o 1 registro en formulario); todas las columnas requeridas por el manifiesto deben estar presentes y con tipo válido. | HTTP `422` detallando qué columnas faltan o tienen tipo inválido, sin stack traces. |
| **Acceso / Autorización** | Sesión inválida/caducada o acceso a recurso ajeno. | HTTP `401` (redirige a login Keycloak en UI) o `403`: *"No tienes permisos para acceder o modificar este recurso"*. |

---

## 3. Backlog Obligatorio (MVP · 15 sesiones)

Todas las historias cubren las **5 funciones de negocio** (`CSV`, `Entrenamiento`, `Métricas y residuos`, `Modelo registrado`, `Predicción`) y los **3 roles** (`lector`, `analista`, `administrador`), e incluyen **resultado observable** y **responsable**.

### HU-01 · Autenticación OIDC + PKCE con MFA obligatorio y sesión BFF
- **Función de negocio:** Transversal (Identidad y Acceso)
- **Roles:** `lector`, `analista`, `administrador`
- **Responsable:** Especialista Seguridad / IAM + BFF
- **Resultado observable:** El usuario accede con contraseña + TOTP en Keycloak y navega con una cookie de sesión opaca sin que ningún JWT llegue al almacenamiento del navegador.
- **Criterios de aceptación (Given / When / Then):**
  - **Given** un usuario registrado en Keycloak con rol asignado y sin sesión activa, **When** accede a la aplicación web e introduce contraseña y código TOTP válidos en Keycloak, **Then** el BFF completa OIDC+PKCE, guarda los tokens en Redis, emite una cookie opaca `HttpOnly; Secure; SameSite=Lax` y redirige al panel según su rol, sin exponer ningún JWT en HTML, `localStorage` ni `sessionStorage`.
  - **Given** un usuario que aún no ha configurado TOTP o introduce un código TOTP erróneo, **When** intenta completar el login, **Then** Keycloak exige configurar o reintentar el MFA y la aplicación no crea ninguna sesión.

### HU-02 · Carga y validación de CSV con asignación de propietario
- **Función de negocio:** 1. CSV
- **Rol:** `analista`
- **Responsable:** Desarrollador Backend / Datos
- **Resultado observable:** El CSV validado queda almacenado en el volumen de archivos y su registro (nombre, columnas, filas, `owner_id`) aparece en PostgreSQL y en la lista de datasets del analista.
- **Criterios de aceptación (Given / When / Then):**
  - **Given** un `analista` autenticado con un archivo `.csv` UTF-8 válido dentro del límite de 10 MB, 50.000 filas y 100 columnas, **When** lo sube seleccionando una columna objetivo numérica existente, **Then** el sistema guarda el archivo con identificador UUID en el volumen de archivos, registra `owner_id` en PostgreSQL y muestra un resumen de columnas y filas en la interfaz.
  - **Given** un `analista` que sube un archivo corrupto, no CSV, mayor de 10 MB o con columna objetivo no numérica, **When** envía el formulario o petición API, **Then** el sistema rechaza la carga (`413` o `422`), no persiste datos parciales y muestra un error comprensible indicando el motivo exacto.
  - **Given** un usuario con rol `lector`, **When** intenta acceder al endpoint o formulario de subida de CSV, **Then** recibe `403 Forbidden` con mensaje comprensible y no se crea ningún recurso.

### HU-03 · Lanzamiento y seguimiento de entrenamiento asíncrono en Redis/RQ
- **Función de negocio:** 2. Entrenamiento
- **Rol:** `analista`
- **Responsable:** Ingeniero ML / Worker RQ
- **Resultado observable:** El entrenamiento se encola inmediatamente en Redis (`queued`), el Worker RQ entrena el `Pipeline` con uno de los 11 estimadores y actualiza el estado en PostgreSQL (`started` ➔ `finished` o `failed`).
- **Criterios de aceptación (Given / When / Then):**
  - **Given** un `analista` propietario de un dataset válido y uno de los 11 estimadores scikit-learn seleccionados (lineales, árboles, KNN, SVR o MLP), **When** solicita iniciar un entrenamiento, **Then** FastAPI encola el trabajo en Redis/RQ, crea el experimento en estado `queued` en PostgreSQL y devuelve su ID en menos de 1 segundo sin bloquear el servidor web.
  - **Given** que el `analista` ya tiene 2 trabajos activos simultáneos, **When** intenta lanzar un tercero, **Then** la API responde `429 Too Many Requests` con un aviso claro de límite de concurrencia.
  - **Given** un `analista` A, **When** intenta entrenar usando un dataset cuyo `owner_id` pertenece al `analista` B, **Then** el sistema responde `403 Forbidden` y no encola ningún trabajo.

### HU-04 · Consulta de métricas y análisis de residuos
- **Función de negocio:** 3. Métricas y residuos
- **Rol:** `analista` y `lector`
- **Responsable:** Ingeniero ML + Frontend Jinja2
- **Resultado observable:** La interfaz y la API muestran $R^2$, RMSE, MAE y la distribución/gráfico de residuos (valor real vs. predicho y residuo) para el experimento finalizado.
- **Criterios de aceptación (Given / When / Then):**
  - **Given** un experimento en estado `finished` del `analista` propietario (o publicado para el `lector`), **When** accede a la ficha del experimento, **Then** visualiza las métricas $R^2$, RMSE y MAE en formato numérico legible y un gráfico o tabla de residuos calculados sobre el conjunto de validación.
  - **Given** un experimento en estado `failed` (por ejemplo, timeout de 120 s o error numérico), **When** el usuario consulta su estado, **Then** ve un mensaje comprensible de fallo sin trazas internas ni rutas del servidor.

### HU-05 · Registro de modelo completo y manifiesto
- **Función de negocio:** 4. Modelo registrado
- **Rol:** `analista`
- **Responsable:** Desarrollador Backend + ML
- **Resultado observable:** El pipeline completo (preprocesado + estimador entrenado), un archivo `manifest.json` (versión, estimador, columnas esperadas, métricas y hash SHA-256) y la fila en PostgreSQL (`owner_id`, estado publicado/privado) quedan guardados y visibles en el registro de modelos.
- **Criterios de aceptación (Given / When / Then):**
  - **Given** un experimento propio en estado `finished`, **When** el `analista` pulsa "Registrar modelo" (indicando nombre, versión y si es accesible para `lector`), **Then** el sistema verifica la existencia del artefacto y su manifiesto en el volumen de archivos, crea el registro en PostgreSQL con `owner_id` y lo muestra en el catálogo de modelos registrados.
  - **Given** un usuario `lector`, **When** intenta registrar, modificar o eliminar un modelo, **Then** el sistema bloquea la acción con `403 Forbidden`.

### HU-06 · Predicción numérica mediante interfaz web y API protegida
- **Función de negocio:** 5. Predicción
- **Rol:** `lector` y `analista`
- **Responsable:** Desarrollador Backend / FastAPI + BFF
- **Resultado observable:** Al enviar valores válidos de entrada para un modelo registrado accesible, el sistema ejecuta el pipeline completo y devuelve la predicción numérica junto al identificador del modelo usado.
- **Criterios de aceptación (Given / When / Then):**
  - **Given** un modelo registrado accesible (propio del `analista` o publicado para `lector`) y datos de entrada completos y con tipos compatibles con el manifiesto, **When** el usuario envía el formulario Jinja2 o llama al endpoint FastAPI autenticado con JWT válido, **Then** recibe un resultado numérico de regresión (`200 OK`) y la predicción queda trazada sin exponer datos de otros usuarios.
  - **Given** una petición de predicción con columnas faltantes, valores no numéricos en campos numéricos o más de 100 registros en batch, **When** se envía la solicitud, **Then** la API responde `422 Unprocessable Entity` explicando exactamente los campos inválidos.

### HU-07 · Supervisión, auditoría y gestión de límites por administrador
- **Función de negocio:** Transversal (Gobernanza y Operación sobre las 5 funciones)
- **Rol:** `administrador`
- **Responsable:** Desarrollador Backend / Operaciones
- **Resultado observable:** El administrador visualiza el inventario global (datasets, experimentos, modelos y propietarios), el estado de la cola RQ y puede revocar/archivar recursos problemáticos dejando registro de auditoría.
- **Criterios de aceptación (Given / When / Then):**
  - **Given** un usuario autenticado con rol `administrador`, **When** accede al panel administrativo o endpoint de auditoría, **Then** ve todos los datasets, experimentos (incluidos fallidos) y modelos registrados con su `owner_id`, así como el conteo de trabajos en cola RQ.
  - **Given** un `analista` o `lector`, **When** intenta acceder a las rutas administrativas, **Then** recibe `403 Forbidden` y el intento queda registrado en logs de seguridad sin tokens.
  - **Given** un recurso huérfano o que viola políticas del curso, **When** el `administrador` lo archiva o elimina, **Then** desaparece del catálogo activo y se registra en el historial administrativo quién ejecutó la acción y cuándo.

---

## 4. Distinción: Obligatorio (MVP) vs. Ampliaciones

| Categoría | Elementos incluidos |
|---|---|
| **Obligatorio (MVP · Sesiones 1–15)** | • Login OIDC+PKCE vía Keycloak con TOTP MFA obligatorio y sesión BFF (cookie opaca en navegador, tokens en Redis).<br>• Validación de JWT en FastAPI (`iss`, `aud`, `exp`, firma JWKS) y RBAC de 3 roles (`lector`, `analista`, `administrador`).<br>• Propiedad estricta (`owner_id`) en PostgreSQL para datasets, experimentos y modelos.<br>• Flujo completo `CSV -> entrenamiento (RQ, 11 estimadores con hiperparámetros por defecto) -> métricas (R², RMSE, MAE) y residuos -> modelo registrado (pipeline + manifiesto) -> predicción`.<br>• Límites de archivo/filas/columnas/timeout y errores comprensibles.<br>• Despliegue reproducible en Docker Compose detrás de Proxy HTTPS con volúmenes externos. |
| **Ampliaciones (Post-MVP / Si sobra tiempo)** | • Ajuste avanzado de hiperparámetros (`GridSearchCV` / `RandomizedSearchCV`) desde la interfaz.<br>• Comparador visual lado a lado de múltiples experimentos.<br>• Carga de CSV de predicción por lotes grandes (>100 filas) con descarga de CSV resultado.<br>• Eliminación lógica/papelera y cuotas configurables dinámicamente desde base de datos.<br>• Explicabilidad avanzada (SHAP / Permutation Importance) y notificaciones en tiempo real vía WebSockets/SSE. |
