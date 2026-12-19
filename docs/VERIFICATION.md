> Estado histórico: para la fase actual sin precios ni correo, consulta [INTEREST-PHASE.md](INTEREST-PHASE.md). GitHub y Docker ya están disponibles; los bloqueos antiguos de estos documentos no describen el estado actual.

# Estado verificado — 2026-11-24

Actualización de nombres (2026-11-25): el proyecto se llama Aramo, reside en
`/home/mario/Aramo` y Compose usa el nombre `aramo`. Los resultados de la batería
completa que siguen corresponden al 24 de noviembre. El volumen PostgreSQL está
configurado como `aramo_postgres_data`, tras confirmar el propietario que no hay datos
anteriores que conservar. No se ha podido inspeccionar ni modificar Docker por falta
de acceso al socket; el cambio corresponde a la configuración, no a una migración ejecutada.

Tras el traslado: entorno virtual regenerado en la nueva ruta, build frontend y
validación Compose correctos, Ruff correcto; batería local con SQLite: 90 aprobadas
y 3 de integración PostgreSQL omitidas. No se han vuelto a arrancar contenedores.

## Implementado

- Estructura independiente `/home/mario/Aramo`, junto a Concertia.
- React/TypeScript/Vite/Tailwind, UI española responsive y temas claro/oscuro.
- Django/DRF, PostgreSQL, migraciones y Django Admin.
- Motor modular DNS/correo/TLS/HTTP, API, cola persistente, progreso y caché.
- PDF, puntuación con cobertura, evidencias, recomendaciones y documentación.
- Herramientas individuales, páginas informativas, contenido inicial estático y sitemap local sin informes.
- Formulario opcional de interés con consentimiento/código de eliminación y métricas agregadas.
- Filtros SSRF/rebinding, CSRF, cuotas, control de concurrencia, tamaño y tiempo.
- Docker Compose con redes independientes, firewall de escáner, permisos y recursos limitados.
- CI preparada sin despliegue automático; Git local y licencia AGPLv3.

## Pruebas ejecutadas y resultados

1. **93 pruebas Python aprobadas** con PostgreSQL 17.11 real, efímero y en socket Unix privado.
   No se ha instalado un servicio PostgreSQL del sistema ni se ha usado una base de Concertia.
   Incluyen motor con respuestas simuladas, validación IPv4/IPv6, rebinding en redirects,
   destinos efectivos, límites de respuestas, CSRF anónimo, informes no listables/caducidad,
   leads/eliminación, worker→PDF, errores, cuotas atómicas, admisión concurrente y bloqueo global.
   DNSSEC DoH y certificado TLS válidos/fallidos se prueban con respuestas simuladas.
   Se prueba que el proceso del escáner se termine al agotar su tiempo absoluto.
2. **10 pruebas Playwright aprobadas**, escritorio y móvil: navegación, persistencia de tema,
   páginas públicas, selector DKIM, inicio/progreso/resultado con API simulada, escape de evidencia,
   filtro, enlace PDF, errores/cuotas visibles y formulario con token de eliminación.
3. Revisión visual de capturas escritorio y móvil; sin desbordamiento horizontal.
   Capturas locales en `output/playwright/` (ignoradas por Git).
4. TypeScript y build Vite correctos. Bundle principal ~246 kB (~78 kB gzip), CSS ~19 kB (~5 kB gzip).
5. `ruff check`: correcto. `manage.py check`: correcto. Migraciones sin cambios pendientes.
6. `docker compose config --quiet`: correcto; scripts shell pasan `sh -n`.
7. `npm audit`: **0 vulnerabilidades conocidas** en el árbol instalado.
8. `pip-audit -r requirements.txt`: **0 vulnerabilidades conocidas** tras actualizar
   DRF a 3.18.3 y cryptography a 50.0.2. No es garantía de ausencia de vulnerabilidades.
9. `.env` con permisos 0600, ignorado por Git y contexto Docker.

## Bloqueo confirmado

`docker compose up -d --build` falla antes del arranque:

```text
permission denied while trying to connect to the docker API at unix:///var/run/docker.sock
```

`sudo -n` requiere contraseña. Por tanto **no se ha probado el build de imágenes,
el arranque del stack, el firewall real ni una auditoría completa a través de Docker**.
La CI contempla arranque y aislamiento, pero no se ha ejecutado remotamente.
No se presenta la instalación como desplegada, terminada integralmente ni lista para producción.

Intervención necesaria desde una terminal del propietario:

```bash
cd /home/mario/Aramo
sudo docker compose up -d --build --wait --wait-timeout 180
sudo docker compose ps
```

Después, verificar <http://localhost:8090>, health, permisos del escáner, red y un flujo
completo. No ampliar permisos del agente ni abrir puertos a Internet como atajo.

## Límites pendientes, no disfrazados de aprobados

Consultar `docs/CHECKS.md`: SPF estático no es un evaluador por mensaje; DMARC no resuelve
herencia organizativa; DNS no compara todos los autoritativos; DNSSEC depende de un
resolver validador autenticado; TLS legacy/OCSP y endpoints solo IPv6 quedan sin cobertura.
No hay pruebas de carga ni revisión independiente de seguridad. Los textos legales son
borradores locales; la retención dispone de comando manual, no automatización instalada.

`manage.py check --deploy` informa cuatro avisos esperados para HTTP local:
HSTS, redirección SSL y cookies Secure de sesión/CSRF. No se han silenciado; deben
resolverse con la arquitectura HTTPS antes de una futura publicación autorizada.

## Siguientes pasos

1. Desbloquear el arranque Docker mediante el comando concreto anterior.
2. Construir y ejecutar, verificar firewall y flujo completo; corregir cualquier fallo real.
3. Revisar alcance especializado con el propietario y completar comprobaciones avanzadas
   si se requieren antes de considerar cerrada toda la fase 1.
4. Solo tras autorización distinta: publicación, datos legales, dominio, monitorización y operación.

## Rediseño rojo — 2026-11-25

- Archivos de interfaz: `frontend/src/styles.css`, `frontend/src/main.tsx`.
- `npm run build --prefix frontend`: correcto (TypeScript, Vite, prerender).
- Suite existente Playwright: 10/10 aprobadas, API simulada.
- Inicio, DKIM e informe con evidencia abierta: 1440 y 390 px, claro y oscuro (12 combinaciones), HTTP 200, sin overflow ni errores JS.
- Fuente computada: pila sans del sistema; acento #b52b32 / #ff9298.
- Capturas: `output/playwright/redesign-*.png`; revisadas visualmente inicio escritorio claro y móvil oscuro.
- Vite sin errores de render. El CLI de Playwright no encontró Chrome; verificación realizada con Chromium instalado y la API de Playwright existente.
- Aplicación al contenedor pendiente: el daemon Docker rechaza el acceso del usuario actual. Ejecutar `sudo docker compose up -d --build --no-deps frontend`.

## Migración nativa del escáner — 2026-12-19

- El servicio `scanner` de Compose ejecuta `/app/aramo-scanner` (Rust) en lugar del servidor HTTPServer Python; el contrato privado `/scan` se mantiene.
- Imagen `aramo-scanner` reconstruida con firewall iptables de sólo salida pública HTTPS/HTTP, setpriv a UID 10001 y cero capacidades. Comprobado desde el contenedor: UID 10001, CapEff 0 y sin secretos PostgreSQL/Django.
- RPC probado desde el contenedor worker real en las siete categorías (dns, email, tls, http, spf, dmarc, dkim) y petición no autorizada 403.
- Prueba opcional `tests/test_engine_live_optional.py` con ejecución real del worker, RPC nativo, puntuación y PDF: 1 passed (solo se ejecuta con `ARAMO_LIVE_SCANNER_URL` y `ARAMO_LIVE_SCANNER_TOKEN`).
- `cargo test --locked`: 66 passed, 1 ignored; `cargo clippy --locked --all-targets -- -D warnings` limpio. `pytest -q`: 192 passed, 4 omitidas localmente (3 PostgreSQL-only y 1 prueba en vivo opcional).
- Rollback local disponible con la etiqueta de imagen `aramo-scanner:python-fallback`, sin cambiar puertos ni volúmenes.
- Límites restantes: DNS nativo usa DoH y puede variar el orden/conjunto de respuestas; TLS/correo tienen cobertura diferencial y comparaciones en vivo, pero no una prueba de carga integral ni todos los casos de error de red.
