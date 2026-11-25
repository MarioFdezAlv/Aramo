# Changelog

## 0.1.1 — 2026-11-25

- Nombre definitivo: Aramo. Actualizados interfaz, títulos, PDF, identificador del escáner y documentación.
- Se conserva `/home/mario/AuditorCiber` y la configuración Docker para mantener las rutas existentes.

## 0.1.0 — 2026-11-24

- Estructura independiente junto a Concertia, Git local y AGPLv3.
- Motor DNS/correo/TLS/HTTP modular, evidencias y resultados conservadores.
- DNSSEC mediante resolver validador DoH, DKIM por selector y análisis SPF estático.
- API anónima con CSRF, cuotas, cola PostgreSQL, caché, progreso e informes PDF.
- Interfaz React responsive en español, claro/oscuro y herramientas individuales.
- Formulario de interés con consentimiento/eliminación, sin pagos ni emails.
- Métricas diarias, gestión mediante Django Admin y exportación semanal/mensual.
- Contenedores y redes separados; firewall del escáner y puertos solo loopback.
- Pruebas de motor/API/PostgreSQL/navegador y CI sin despliegue público.
- Límites conocidos y bloqueo de arranque Docker documentados explícitamente.
