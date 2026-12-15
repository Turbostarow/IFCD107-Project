# Validación integral y entrega

## 1. Arranque local

```powershell
Copy-Item .env.example .env
docker compose up -d --build
docker compose ps
docker compose exec -T web pytest -q
```

Resultado esperado: servicios `db` y `redis` saludables, `migrate` terminado y todos los tests en verde.

## 2. Flujo funcional

1. Abrir `http://localhost:8085` y autenticar con el usuario local de desarrollo.
2. En `/docs`, importar `data/examples/housing_2000.csv` con objetivo `precio_eur`.
3. Ejecutar `GET /api/datasets/{id}/eda` y verificar `target_available: true`.
4. Ejecutar `POST /api/datasets/{id}/compare` y verificar 11 resultados ordenados por `rmse`.
5. Ejecutar `POST /api/datasets/{id}/experiments` con `estimator_key=ridge`.
6. Consultar `GET /api/datasets/experiments/{id}` hasta `status=completed`.
7. Usar el modelo registrado en `POST /api/datasets/models/{model_id}/predict`.

## 3. Aislamiento

Crear dos sesiones con usuarios distintos y comprobar que el segundo recibe `404` al consultar el UUID de dataset, experimento o modelo del primero. No se debe aceptar `owner_sub` desde el cuerpo de una petición.

## 4. Keycloak y MFA

Arrancar `docker compose --profile full up -d`. Configurar el realm `ifcd107`, el cliente OIDC, los roles `lector`, `analista` y `administrador`, y TOTP obligatorio. En un entorno no `development`, una petición sin Bearer token debe responder `401`.

## 5. Publicación low-cost

Publicar solo después de completar las comprobaciones anteriores. Mantener PostgreSQL, Redis y Keycloak en servicios privados, usar HTTPS público, secretos del proveedor y copias de seguridad. La configuración actual de Caddy con `tls internal` es solo para local.

## Criterio de entrega

- Suite automática verde.
- Flujo de importación, comparación, job, registro y predicción verificado.
- Aislamiento entre dos usuarios verificado.
- MFA y JWT verificados en el perfil `full`.
- Sin secretos en Git ni en capturas o logs.
