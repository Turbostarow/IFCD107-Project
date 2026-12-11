# Sesión 1 · Evidencia y Cierre

**Fecha:** 2026-12-11  
**Alcance:** Documentación inicial del proyecto (Preguntas 1–4), verificación automatizada de entregables sin secretos y primer commit de alcance pequeño.

---

## 1. Criterios de aceptación

| Criterio | Estado | Evidencia |
|---|---|---|
| El backlog contiene las cinco funciones de negocio (`CSV`, `entrenamiento`, `métricas y residuos`, `modelo registrado`, `predicción`) y tres roles (`lector`, `analista`, `administrador`). | **Cumplido** | [02-requisitos-backlog.md](02-requisitos-backlog.md) + comprobación automatizada en `verify_sesion_01.ps1`. |
| El diagrama distingue navegador, API, identidad y almacenamiento. | **Cumplido** | [01-diseno-arquitectura.md](01-diseno-arquitectura.md) (4 subgrafos explícitos en Mermaid). |
| Cada historia tiene un resultado observable y responsable. | **Cumplido** | Historias `HU-01` a `HU-07` (7/7 con `Responsable`, `Resultado observable` y 17 escenarios `Given/When/Then`). |
| Las 6 decisiones previas a programar están cerradas con el usuario/equipo. | **Pendiente (Sesión 2)** | Listadas en la sección 4 de [03-seguridad-amenazas.md](03-seguridad-amenazas.md) para confirmar antes de implementar código. |
| Entorno ejecutable (`docker compose up` y tests de app). | **Pendiente (Sesiones 2–15)** | Fuera del alcance de Sesión 1 (*"No generes aún toda la aplicación"*). |

---

## 2. Comando de prueba y resultado (sin secretos)

**Comando ejecutado:**

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "C:\Users\Alumno\Desktop\IFCD107-Project\scripts\verify_sesion_01.ps1"
```

**Salida observada (código de salida `0`):**

```text
=== Verificacion de entregables Sesion 1 ===
[OK] Existe: .gitignore
[OK] Existe: README.md
[OK] Existe: docs\sesion-01\01-diseno-arquitectura.md
[OK] Existe: docs\sesion-01\02-requisitos-backlog.md
[OK] Existe: docs\sesion-01\03-seguridad-amenazas.md
[OK] Existe: docs\sesion-01\04-revision-y-dod.md

=== Criterio: Diagrama distingue navegador, API, identidad y almacenamiento ===
[OK] Zona presente en diseno: Navegador
[OK] Zona presente en diseno: Identidad
[OK] Zona presente en diseno: API
[OK] Zona presente en diseno: Almacenamiento

=== Criterio: Backlog contiene 5 funciones de negocio y 3 roles ===
[OK] Elemento presente en backlog: CSV
[OK] Elemento presente en backlog: Entrenamiento
[OK] Elemento presente en backlog: tricas y residuos
[OK] Elemento presente en backlog: Modelo registrado
[OK] Elemento presente en backlog: Predicci
[OK] Elemento presente en backlog: lector
[OK] Elemento presente en backlog: analista
[OK] Elemento presente en backlog: administrador

=== Criterio: Historias HU-01..HU-07 con responsable, resultado observable y Given/When/Then ===
Historias: 7 | Responsables: 7 | Resultados observables: 7 | Given/When/Then: 17/17/17
[OK] Todas las historias tienen responsable, resultado observable y Given/When/Then

=== Comprobacion de seguridad: 5 amenazas y ausencia de secretos ===
[OK] Amenaza documentada: Acceso a recursos ajenos
[OK] Amenaza documentada: Fichero malicioso
[OK] Amenaza documentada: Fuga de tokens
[OK] Amenaza documentada: Agotamiento de recursos
[OK] Amenaza documentada: Suplantaci
[OK] Sin secretos ni tokens reales en los archivos de Sesion 1

Resultado final: 0 fallos
```

---

## 3. Resumen de cierre

- **Qué funciona:**
  - Repositorio local inicializado en `C:\Users\Alumno\Desktop\IFCD107-Project` y enlazado a `https://github.com/Turbostarow/IFCD107-Project.git` en rama `main`.
  - Documentación completa y encadenada de Sesión 1 (Preguntas 1 a 4): arquitectura, backlog Given/When/Then, análisis de 5 amenazas y revisión de viabilidad con DoD.
  - Verificación automática ejecutada sin errores (`0 fallos`) y sin secretos en el repositorio.
- **Qué falla o queda pendiente:**
  - No hay servicios ni aplicación Python ejecutándose todavía (por alcance de Sesión 1).
  - Quedan pendientes de confirmación las 6 decisiones técnicas previas a programar (visibilidad `is_published`, claim de roles Keycloak, dominio TLS local, `joblib`+SHA-256, CSRF BFF y límites `.env.example`).
- **Qué se continuará (Sesión 2):**
  - Cerrar las 6 decisiones técnicas previas.
  - Crear la estructura inicial del proyecto (`src/`, `docker-compose.yml`, `.env.example`), el contrato temprano `CurrentUser(sub, roles)` y el esquema base de PostgreSQL con `owner_id`.
