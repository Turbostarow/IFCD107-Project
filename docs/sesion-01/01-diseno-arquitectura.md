# Sesión 1 · Pregunta 1 — Diseño y Arquitectura

**Rol asumido:** Arquitecto docente  
**Contexto:** Aplicación Python de regresión para un curso de 45 horas (15 sesiones de 3 horas), sin generar aún la aplicación completa.  
**Stack:** FastAPI, Jinja2, scikit-learn, PostgreSQL, Redis/RQ, Keycloak, Proxy HTTPS y Docker Compose.

---

## 1. Diagrama de arquitectura

El diagrama distingue explícitamente las cuatro áreas solicitadas (**Navegador**, **Identidad**, **API / Aplicación** y **Almacenamiento**) sobre la red interna de Docker Compose y bajo el principio clave: **el navegador no guarda los JWT; el backend conserva los tokens**.

```mermaid
flowchart LR
    subgraph EXT["Zona 1: Navegador (Cliente externo)"]
        NAV["Navegador Web<br/>Formularios · Gráficos · Predicciones<br/>Solo cookie de sesión opaca"]
    end

    subgraph DC["Docker Compose · Red interna"]
        PROXY["Proxy HTTPS<br/>Terminación TLS y enrutado"]

        subgraph ID["Zona 2: Identidad"]
            KC["Keycloak<br/>OIDC + PKCE · JWKS<br/>Contraseña + TOTP MFA obligatorio"]
            DB_ID[("BD de identidad<br/>Volumen externo")]
            KC <--> DB_ID
        end

        subgraph API["Zona 3: API y Aplicación"]
            APP["Aplicación Python<br/>Jinja2 interfaz web<br/>BFF sesión en servidor<br/>FastAPI API protegida<br/>Roles: lector, analista, administrador"]
            WORKER["Worker RQ<br/>Pipeline: preparación + modelo<br/>11 estimadores scikit-learn:<br/>Lineales, Árboles, KNN, SVR, MLP"]
        end

        subgraph STORE["Zona 4: Almacenamiento"]
            REDIS[("Redis<br/>Cola de trabajos + sesiones BFF<br/>Volumen externo")]
            PG[("PostgreSQL aplicación<br/>Datasets, experimentos, modelos, propietario<br/>Volumen externo")]
            FS[("CSV y artefactos<br/>Pipeline completo + manifiesto<br/>Volumen externo archivos")]
        end
    end

    NAV <-->|"HTTPS + Cookie opaca"| PROXY
    PROXY -->|"Tráfico web y API"| APP
    PROXY -->|"Flujo login MFA"| KC
    APP <-->|"OIDC + PKCE · tokens y JWKS"| KC
    APP <-->|"Sesiones BFF"| REDIS
    APP -->|"Encolar entrenamiento"| REDIS
    REDIS -->|"Desencolar trabajo"| WORKER
    APP <-->|"Metadatos y propiedad"| PG
    WORKER <-->|"Estado, métricas y registro"| PG
    APP -->|"Guardar CSV y leer artefactos"| FS
    WORKER <-->|"Leer CSV y escribir pipeline + manifiesto"| FS
```

### Flujo de las 5 funciones de negocio

`CSV` ➔ `Entrenamiento (RQ)` ➔ `Métricas y residuos (R², RMSE, MAE)` ➔ `Modelo registrado (Pipeline + manifiesto)` ➔ `Predicción (salida numérica)`

---

## 2. Responsabilidades por componente

| Zona | Componente | Responsabilidades principales |
|---|---|---|
| **Navegador** | Cliente Web | Renderizar formularios Jinja2, tablas, gráficos de métricas/residuos y formularios de predicción. Enviar únicamente una **cookie de sesión opaca** (`HttpOnly`). Nunca almacena ni manipula `access_token` o `refresh_token`. |
| **Perímetro** | Proxy HTTPS | Terminar TLS (HTTPS), aplicar límites iniciales de tamaño de petición y cabeceras `X-Forwarded-*`, y enrutar hacia la Aplicación Python y Keycloak dentro de la red interna. |
| **Identidad** | Keycloak | Actuar como proveedor OIDC/OAuth2 con **PKCE**, exigir **contraseña + TOTP (MFA obligatorio)**, gestionar usuarios y roles (`lector`, `analista`, `administrador`), emitir tokens JWT firmados y exponer el endpoint **JWKS**. |
| **Identidad** | BD de identidad | Persistir usuarios, credenciales, secretos TOTP y configuración del realm de Keycloak en un volumen externo. |
| **API / App** | Aplicación Python (Jinja2 + BFF) | Servir la interfaz web HTML, actuar como **Backend-for-Frontend (BFF)**: ejecutar el intercambio OIDC+PKCE, guardar los tokens en sesión de servidor (Redis) y emitir al navegador solo una cookie opaca. |
| **API / App** | Aplicación Python (FastAPI) | Exponer endpoints REST protegidos para CSV, entrenamientos, métricas, modelos registrados y predicciones. Validar JWT (**firma vía JWKS, emisor `iss`, audiencia `aud` y caducidad `exp`**), aplicar RBAC (3 roles) y verificar propiedad de recursos. |
| **API / App** | Worker RQ + scikit-learn | Consumir trabajos de entrenamiento desde Redis/RQ en segundo plano. Ejecutar un `Pipeline` unificado (preprocesado + estimador) sobre los 11 regresores, calcular $R^2$, RMSE, MAE y residuos, y guardar el pipeline completo + manifiesto. |
| **Almacenamiento** | Redis | Almacenar la cola de trabajos RQ (estado, reintentos, timeout) y las sesiones del BFF (mapeo cookie opaca → tokens y claims de sesión con TTL) en volumen externo. |
| **Almacenamiento** | PostgreSQL (aplicación) | Persistir entidades relacionales: `datasets`, `experiments` (trabajos, métricas, residuos resumidos), `registered_models` y `owner_id` (propietario) en volumen externo. |
| **Almacenamiento** | CSV y artefactos | Almacenar los ficheros CSV validados y los artefactos generados por el Worker (pipeline serializado + manifiesto JSON con metadatos y hash) en un volumen compartido externo. |

---

## 3. Supuestos del diseño

1. **Formato docente (45 horas / 15 sesiones de 3 horas):** el diseño prioriza claridad pedagógica, baja duplicación de código y entrega incremental por bloques (sesiones 1–4, 5–8, 9–11, 12–13, 14–15).
2. **Problema de negocio acotado a regresión tabular:** todos los datasets son ficheros CSV UTF-8 con una columna objetivo numérica continua y columnas predictoras numéricas o categóricas de baja/media cardinalidad.
3. **Catálogo de 11 estimadores scikit-learn (propuesta concreta dentro de las 5 familias del diagrama):**
   - *Lineales (4):* `LinearRegression`, `Ridge`, `Lasso`, `ElasticNet`
   - *Árboles y ensambles (4):* `DecisionTreeRegressor`, `RandomForestRegressor`, `ExtraTreesRegressor`, `GradientBoostingRegressor`
   - *Vecinos (1):* `KNeighborsRegressor`
   - *Máquinas de soporte (1):* `SVR`
   - *Red neuronal (1):* `MLPRegressor`
4. **Identidad delegada:** no se implementan tablas propias de contraseñas ni verificación TOTP en FastAPI; toda autenticación y MFA reside en Keycloak.
5. **Misma capa de dominio:** las vistas Jinja2 (vía BFF) y los endpoints FastAPI (vía JWT/sesión) invocan los mismos servicios de dominio y reglas de autorización.
6. **Entorno de despliegue:** Docker Compose en máquina local o servidor de aula con volúmenes externos persistentes para PostgreSQL, BD de identidad, Redis y archivos.

---

## 4. Alcance mínimo comprobable (MVP de 15 sesiones)

El proyecto se considera funcionalmente comprobable cuando, levantando el stack con `docker compose up`, se puedan demostrar de extremo a extremo estos hitos sin tocar el código manualmente:

1. **Acceso autenticado con MFA:** un usuario inicia sesión mediante Proxy HTTPS + Keycloak (contraseña + TOTP), obtiene una cookie de sesión opaca en el navegador y no existe ningún JWT visible en `localStorage`, `sessionStorage`, cookies legibles por JS ni HTML.
2. **Carga de CSV con propiedad:** un `analista` sube un CSV válido (con columna objetivo definida), el sistema lo valida y lo registra en PostgreSQL asociado a su `owner_id`.
3. **Entrenamiento asíncrono en RQ:** el `analista` lanza un entrenamiento seleccionando uno de los 11 estimadores; la API responde inmediatamente con un identificador de trabajo (`queued`/`started`) sin bloquear el hilo web, y el Worker RQ completa el entrenamiento.
4. **Métricas y residuos observables:** al finalizar, se consultan y visualizan $R^2$, RMSE, MAE y datos de residuos (reales vs. predichos / error residual) asociados al experimento.
5. **Registro de modelo y manifiesto:** el `analista` registra el modelo entrenado; existe un artefacto de pipeline completo + manifiesto JSON en el volumen de archivos y su fila correspondiente en PostgreSQL con propietario.
6. **Predicción verificable:** un `analista` (sobre sus modelos) o un `lector` (según permisos de lectura) envía valores de entrada desde formulario o API y recibe la predicción numérica calculada por el pipeline completo.
7. **Control de roles y límites:** un `lector` no puede subir CSV ni entrenar; un `analista` no puede modificar ni borrar recursos de otro `analista`; el `administrador` puede auditar/gestionar usuarios o recursos; y los errores de validación/límites devuelven mensajes comprensibles.
