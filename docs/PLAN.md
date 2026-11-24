# Plan técnico — fase 1

Proyecto independiente en `/home/mario/AuditorCiber`, junto a Concertia, sin moverlo.
Nombre provisional: Claro · auditor de dominios. Licencia AGPL-3.0-only.

## Decisiones
- React + TypeScript + Vite + Tailwind. Django 5.2 LTS, DRF, PostgreSQL 17.
- Cola persistente en PostgreSQL y un worker con bloqueo advisory global: sin Redis/Celery para una concurrencia inicial de una auditoría. Cola máxima 20; caché 15 minutos; límite 5 solicitudes/IP/hora.
- Escáner separado del API/worker: sin credenciales de BD, sin volúmenes del host, red propia y firewall de salida. Entrada por token de servicio; no se publica ningún puerto del escáner.
- Resolución pública con dnspython; HTTPX con conexiones fijadas a IP validada, conservando Host y SNI. Verificación TLS habilitada. Sin proxies de entorno ni redirects automáticos.
- Presupuesto de consultas y tiempo; máximo 3 redirecciones y 64 KiB de respuesta. TLS 1.0/1.1 nunca se califican como deshabilitados si el cliente no puede comprobarlos.
- DNSSEC mediante resolver validador por DoH autenticado, sin afirmar validación local de cadena.
- Informes con UUID aleatorio, no listables y noindex; sin autenticación pública. Son enlaces de acceso: quien los conoce puede leerlos. Caducidad 7 días.
- Leads con consentimiento explícito, sin envío de correos, precios ni pagos. Retención 90 días y eliminación mediante token.
- Métricas agregadas y Django Admin; conservación limitada. Sin servicios recurrentes configurados en el host.
- Docker local en 127.0.0.1:8090. Nada expuesto a Internet. Admin en servicio separado, solo loopback:8091.

## Preflight
Se revisó Internet.nl (https://github.com/internetstandards/Internet.nl), solución existente de cumplimiento de estándares. Se conserva el desarrollo solicitado: alcance más pequeño, UX en español y stack React/DRF obligatorio. No se copia código ni se incorpora infraestructura externa de pago.
Django 5.2 LTS y Python 3.13 compatibles: https://docs.djangoproject.com/en/5.2/releases/5.2/.
Vite: https://vite.dev/guide/. HTTPX: https://www.python-httpx.org/advanced/transports/.

## Bloques y validación
1. Motor DNS/correo/TLS/HTTP y pruebas simuladas (incluidas SSRF, redirects, rebinding y límites).
2. API, cola, progreso, PDF, leads y estadísticas. Pruebas API y PostgreSQL.
3. UI responsive, modos claro/oscuro, herramientas y documentación; build TypeScript y navegación.
4. Compose, CI y operación local. Arranque real condicionado a acceso al daemon Docker.

## Exclusiones
Sin despliegue público, dominio, SEO de lanzamiento, monitorización recurrente, cuentas públicas, pagos ni sistemas de clientes. Los textos legales son borradores para entorno local; requieren datos del titular antes de publicar.
