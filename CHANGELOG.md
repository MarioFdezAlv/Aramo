# Changelog

## Sin publicar

- Healthcheck privado del worker basado en progreso persistido y detección de señal caducada.
- RPC Rust: lecturas de cabecera estrictamente acotadas, versiones HTTP exactas y healthcheck HTTP que libera concurrencia.
- Benchmark inicial reproducible del RPC completo contra la imagen Python, con métricas cgroup y comparación semántica por pares.
- Exclusión de backups, artefactos y resultados locales del contexto Docker; revisión inicial visual/accesibilidad documentada con sus límites.

## 0.1.9 — 2026-12-19

- Escáner privado migrado a binario Rust (`aramo-scanner`) con las siete categorías: DNS, correo (SPF/DMARC/DKIM/MX/MTA-STS/TLS-RPT), TLS, HTTP y herramientas SPF/DMARC/DKIM.
- Conservado el contrato `/scan` autenticado, el worker con bloqueo PostgreSQL y la imagen aislada con firewall, UID sin privilegios y límites de recursos.
- Añadidas pruebas diferenciales de resultados frente a Python e integración opcional worker→RPC→PDF; 66 pruebas Rust y 192 Python correctas.
- Corrección de seguridad Django 5.2.20 y de la prueba de retención en CI.

## 0.1.8 — 2026-11-25

- Composición editorial: marca y título serif, rojo granate y fondo cálido.
- Formulario en superficie independiente; herramientas alineadas en listado, sin bloques promocionales.
- Adaptación de informes, páginas informativas, móvil y tema oscuro al mismo sistema visual.
- Build y 10 pruebas correctos; 12 combinaciones de vistas/temas/tamaños sin overflow ni errores JS.

## 0.1.7 — 2026-11-25

- Inicio reorganizado como herramienta: formulario compacto, listado de comprobaciones y ayuda desplegable.
- Eliminados eslogan, panel lateral, tarjetas promocionales y pasos redundantes.
- Se mantienen el rojo, los dos temas, informes, PDF y formulario de interés opcional.
- Build y 10 pruebas funcionales correctos; 12 vistas sin overflow ni errores JavaScript.

## 0.1.6 — 2026-11-25

- Identidad roja con fondos neutros y variantes accesibles claro/oscuro.
- Jerarquía tipográfica, controles contenidos, superficies tonales y textos más directos.
- Retirada la ilustración ornamental; informes mantienen colores semánticos independientes.
- Build correcto, 10 pruebas de navegador aprobadas y 12 vistas verificadas sin desbordamiento.

## 0.1.5 — 2026-11-25

- Acceso privado al frontend por la IP de Tailscale en el puerto 8090, conservando localhost.
- Hosts permitidos de Django ampliados a la IP y nombre del servidor en Tailscale.
- Administración permanece solo en loopback; no se configura publicación en Internet.

## 0.1.4 — 2026-11-25

- Arranque automático de db, api, worker, scanner y frontend mediante `restart: unless-stopped`.
- Migración excluida del reinicio automático; no se añaden cron ni unidades systemd.

## 0.1.3 — 2026-11-25

- Volumen PostgreSQL configurado como `aramo_postgres_data`, por petición del propietario, que confirma que no hay datos anteriores que conservar.
- Retirada la compatibilidad con el nombre anterior; sin operaciones de borrado o migración en Docker.

## 0.1.2 — 2026-11-25

- Carpeta del proyecto trasladada a `/home/mario/Aramo`, junto a Concertia.
- Proyecto Compose y paquete Python renombrados a `aramo`; rutas y documentación actualizadas.
- Se mantiene explícitamente el nombre físico del volumen PostgreSQL `auditorciber_postgres_data` para conservar compatibilidad con instalaciones anteriores. No se borran ni migran datos.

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
