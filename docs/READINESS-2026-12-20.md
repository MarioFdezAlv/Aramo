# Revisión inicial de preparación — 2026-12-20

## Alcance y método

Revisión inicial, no auditoría exhaustiva ni certificación de producción. Skills:
prod-readiness-auth-audit y guías de seguridad Django/React; reglas PostgreSQL para
restauración aislada. Lectura de configuración/código, búsqueda de bypasses y stubs
en fuentes versionadas, inspección de estado local y ensayo de backup/restauración.
No se han leído valores de secretos ni inspeccionado contenido personal de tablas.

## Hallazgos / acciones

- R01 — deuda operativa, corregida: docs/LAUNCH.md describía Docker como inaccesible,
  scanner anterior y tarifas. Conservado el documento antiguo y publicada checklist
  actual coherente con INTEREST-PHASE.md. No se han cambiado servicios comerciales.
- R02 — recuperación local, verificada: infrastructure/backup.py generó archivo 0600
  y restauró en contenedor PostgreSQL sin red, con comprobación de django_migrations.
  Esto verifica restaurabilidad del dump, no integridad semántica de cada registro
  ni recuperación completa del servidor. Archivo privado conservado fuera de Git.
- R03 — disponibilidad, pendiente: docker-compose.yml / servicio worker carece de
  healthcheck; `running` no prueba que atienda cola. Próximo trabajo: señal de vida y
  pruebas de fallo, sin mostrar dominios ni solicitudes en métricas públicas.
- R04 — privacidad operativa, pendiente: retención automática solo en el perfil público
  (infrastructure/compose.production.yml). El entorno local no promete purga automática.
  No se han borrado datos; requiere revisar y confirmar política antes de activarla.
- R05 — publicación, bloqueada por datos del titular: PUBLIC_SITE_FILE no está definido
  en API local; dominio/HTTPS/legal y destino offsite no verificados. Credencial de correo
  ausente es intencional: CONTACT_ENABLED=0 y envío de correo fuera de alcance.
- R06 — rendimiento/paridad, pendiente: ENGINE-PLAN.md reconoce falta de benchmark
  completo y límites de IPv6/IDNA/comportamiento entre resolutores. No se afirma mejora
  de rendimiento ni equivalencia exhaustiva por haber migrado el binario.

## Autenticación/configuración: observaciones limitadas

No coincidencias en la búsqueda dirigida de mock_, test_token, bypass, skip.*verify,
TODO/FIXME/NotImplementedError sobre fuentes propias versionadas seleccionadas.
Esto no demuestra ausencia universal de bypasses. RPC exige Bearer; settings activa
middleware de autenticación/CSRF y DEBUG=False. production_security rechaza settings
 de test, claves de ejemplo, hosts incoherentes y ausencia de HTTPS/contenido público.
Se verificó presencia/ausencia de variables, nunca sus valores secretos.

El entorno inspeccionado es local (ARAMO_ENV y HTTPS ausentes), no un despliegue público
mal configurado. No aplicar cookies Secure/HSTS a su acceso HTTP local ni abrir puertos
para aparentar preparación. Auditoría frontend completa y pruebas visuales pendientes.

## R03 — señal de progreso implementada

Worker publica un heartbeat privado (0600, sustitución atómica) tras consultar la
cola y después de persistir cada categoría. No utiliza hilo/temporizador independiente.
El healthcheck comprueba PID vivo, fase y edad monotónica inferior a 90 segundos;
señal ausente, caducada, inválida o reloj incoherente falla cerrado. No incluye IDs,
dominios ni datos de usuarios. Intervalo Compose 15s, tres fallos antes de unhealthy.

No cambia el advisory lock ni la concurrencia. Una categoría bloqueada deja de
renovar progreso; una cola vacía sigue saludable. Healthcheck no equivale a alerta
externa ni reinicio automático: Docker restart:unless-stopped solo reinicia procesos
que salen, no contenedores meramente unhealthy. Quedan alertas y recuperación guiada.
La señal no certifica el estado funcional del scanner ni la antigüedad de cada trabajo.

## R07 — revisión visual/accesibilidad inicial (2026-12-20)

Navegador Chromium real contra la instancia local Tailscale. Portada, informe simulado
con estados Correcto/Advertencia y selector de idioma sin resultados: sin elementos de
texto por debajo de los umbrales WCAG AA 4.5:1 (3:1 para texto grande) en la comprobación
dirigida de contraste calculado; controles del formulario con nombre accesible. No se
modificaron estilos: no había fallo demostrado que justificara un rediseño.

Alcance limitado: sonda propia sin motor de accesibilidad completo, sin lector de
pantalla, zoom 200/400%, alto contraste forzado, todas las traducciones ni todos los
estados. No equivale a certificación WCAG. `check --deploy` local devuelve W004/W008/
W012/W016 por HTTP local deliberado; producción activa cookies Secure, redirección y
HSTS. No se aplicaron esas opciones al entorno local.

## R08 — límites RPC y salud del scanner

La revisión del parser encontró que la última lectura podía superar MAX_HEADER_BYTES
antes de comprobar el terminador. Ahora cada lectura está acotada al restante y se
rechaza cualquier cabecera cuyo terminador exceda el límite; solo se aceptan HTTP/1.0
y HTTP/1.1 exactos. Regression test con cabecera sobredimensionada y versión inválida.

El healthcheck anterior solo hacía connect(): consumía un permit durante el timeout de
lectura sin probar HTTP. Ahora envía GET /scan sin credenciales, exige respuesta 403 y
cierra; prueba repetida >MAX_CONCURRENCY seguida de RPC para demostrar que no retiene
huecos. Compose usa `/app/aramo-scanner --healthcheck`. No se relaja autenticación de
POST /scan ni se modifica firewall/UID. Rust: 67 passed, 1 ignored; Clippy estricto.

## R09 — contexto de construcción y despliegue RPC

CI run 50605897717 verde para ae37f2a. Scanner local reconstruido y Healthy; las siete
categorías respondieron 200 desde worker real tras el cambio. El healthcheck HTTP nativo
funciona en Compose.

Los artefactos Rust locales ocupaban 5,2 GiB en engine/target (ignorados por Git, no
borrados). .dockerignore no excluía target/, backups/, output/ ni resultados de
Playwright: se añaden para evitar enviar copias locales o artefactos innecesarios al
daemon. No se copian al imagen; es higiene de contexto, no una corrección de exposición
publicada. No se afirma una medición de mejora sin comparar transferencia equivalente.

## R10 — benchmark inicial del RPC completo

Script reproducible `engine/benchmarks/run_rpc_live_benchmark.sh`; comparador y siete
pruebas unitarias añadidos. Tres rondas intercaladas, siete categorías, example.com,
una petición cada vez, imágenes Python fallback/Rust con entrypoint real, 1 CPU y 256
MiB. 21/21 parejas coincidieron en ID/estado/gravedad/peso.

Media agregada: Rust 0,1259 s, Python 0,7357 s; razón de medias 5,844. CPU delta tras
warmup: 0,2804/13,7165 s. memory.peak desde arranque (incluye entrypoint/warmup/hijos):
9872/72488 KiB. Son observaciones puntuales, no significación estadística ni capacidad
general: red pública no controlada, solo example.com/concurrencia 1, resolvedor y
arquitectura distintos. DKIM sin selector crea proceso en Python y distorsiona razones
individuales; se usa razón de medias, no media de razones. Detalle en ENGINE-PLAN.md.
Una ejecución independiente del ejecutor (1 ronda) repitió 7/7 coincidencias y razón
5,731. Contenedores/red temporales eliminados; artefactos crudos locales ignorados por Git.
