# API v1 (local)

Todas las respuestas JSON. Errores de validación: 400; CSRF: 403; límite: 429;
cola llena: 503. Las respuestas de informes tienen Cache-Control no-store y X-Robots-Tag.

1. `GET /api/csrf/`: cookie técnica y `csrfToken`. Enviar `X-CSRFToken` en POST,
   junto con la cookie. Se exige incluso a usuarios anónimos.
2. `POST /api/audits/`: `{ "domain": "example.com", "tool": "all", "selector": "" }`.
   `tool`: all/dns/spf/dmarc/dkim/ssl/cabeceras-http. Devuelve UUID y 202 o 201 si reutiliza caché.
3. `GET /api/audits/{uuid}/`: estado queued/running/completed/failed, progreso por categorías,
   findings y score. Consultar cada 2,5 segundos, no en bucle intensivo.
4. `GET /api/audits/{uuid}/pdf/`: descarga PDF completado; 409 mientras no esté completado.
5. `POST /api/leads/`: `{ "email": "persona@example.com", "service": "correo", "consent": true }`.
   Servicios: correo/spf/dkim/dmarc/tls/dns/cabeceras/integral.
   Devuelve un código de eliminación de alta entropía **una sola vez**.
6. `POST /api/leads/delete/`: `{ "token": "codigo" }`; elimina y devuelve 204.
7. `GET /api/health/`: estado básico de API y DB (no certifica escáner ni worker).

No existen endpoints para listar informes, descargar leads ni consultar métricas anónimamente.
No hay CORS abierto. La UI y API comparten origen mediante nginx.

## Resultado individual

`id`, `name`, `category`, `status`, `severity`, `evidence`, `explanation`,
`consequences`, `recommendation`, `docs`, `weight`.
Estados: Correcto, Recomendación, Advertencia, Error, No verificable, No aplicable.
`score.value` puede ser null; `score.coverage` debe mostrarse siempre junto a la nota.
