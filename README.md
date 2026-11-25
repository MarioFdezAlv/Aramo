# Aramo

Plataforma gratuita y de código abierto para comprobar DNS, correo, TLS y cabeceras HTTP.
React/TypeScript/Vite/Tailwind + Django/DRF + PostgreSQL. Licencia **AGPL-3.0-only**.

> Fase 1, instalación local de desarrollo. No es una certificación de seguridad.
> El despliegue público, la monitorización periódica y los pagos no están autorizados ni configurados.
> Estado comprobado y bloqueos: [docs/VERIFICATION.md](docs/VERIFICATION.md).

## Organización

```text
/home/mario/
├── Concertia/           # Proyecto existente: no modificado
└── Aramo/               # Este repositorio independiente
    ├── frontend/       # Aplicación React y pruebas de navegador
    ├── backend/
    │   ├── config/     # Django y API
    │   ├── audits/     # Cola, modelos, progreso, límites y comandos
    │   ├── scanners/   # DNS, email, TLS, HTTP; sin dependencia de Django
    │   ├── reports/    # PDF
    │   ├── leads/      # Interés, consentimiento y eliminación
    │   └── monitoring/# Métricas agregadas, no auditorías recurrentes
    ├── infrastructure/ # Imágenes, proxy, firewall y bootstrap
    ├── tests/          # Pruebas simuladas y PostgreSQL real
    └── docs/           # Plan, decisiones, alcance y evidencias
```

## Arranque Docker local

Requiere Docker Engine con Compose v2 y permiso de acceso al daemon. En este host,
el usuario actual no lo tiene: utilizar `sudo` desde una terminal del propietario.

```bash
cd /home/mario/Aramo
# Solo la primera vez, si no existe .env (ya se ha generado en este host):
python3 infrastructure/init_env.py
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 180
docker compose ps
```

En este host, sustituir `docker` por `sudo docker` cuando proceda. No ejecutar
`init_env.py` de nuevo: se niega a sobrescribir la configuración existente.

- Web local: <http://localhost:8090>
- Web desde la red doméstica: <http://192.168.1.137:8090>. `LAN_IP` debe coincidir con la IP del servidor; reservarla en DHCP si cambia.
- Web por Tailscale: <http://100.114.191.116:8090> (dispositivo conectado a la misma tailnet y autorizado por sus reglas).
  El frontend escucha en loopback, `LAN_IP` y `TAILSCALE_IP`, no en todas las interfaces.
  En otro host, actualizar `LAN_IP`, `TAILSCALE_IP` y `ALLOWED_HOSTS` en `.env`.
  Tailscale debe estar conectado antes de iniciar los contenedores.
- Admin: <http://localhost:8091/admin/> (puerto separado, loopback; requiere cuenta de administrador).
- API, DB y escáner no publican puertos propios. No se monta el socket Docker.
- Los puertos 3000/8000/8080 de Concertia no se usan ni se modifican.
- El proyecto Compose se llama `aramo` (contenedores/redes con ese prefijo).
  Los cinco servicios persistentes usan `restart: unless-stopped`: arrancan al iniciar
  Docker y se recuperan de fallos, salvo que se hayan detenido manualmente.
  `migrate` es una tarea puntual sin reinicio automático. Docker debe estar habilitado
  al arrancar el sistema (en este host ya lo está). Tras modificar estas políticas,
  aplicarlas a los contenedores existentes con `docker compose up -d --no-build`.
  El volumen PostgreSQL se llama `aramo_postgres_data`. No se reutiliza el volumen
  del nombre anterior: el propietario confirmó que no contiene datos que conservar.
- Para acceder desde otro ordenador sin publicar la web: `ssh -L 8090:127.0.0.1:8090 mario@IP_DEL_SERVIDOR`.
- Crear un administrador manual: `docker compose exec api python manage.py createsuperuser`.
- Estado: `docker compose ps`; logs acotados: `docker compose logs --tail=50`.
- Detener sin eliminar la base de datos: `docker compose down` (**no añadir `-v`**).

La primera construcción descarga imágenes y dependencias. El escáner configura un firewall
en su propio namespace y baja a UID 10001 sin capacidades antes de analizar. Si no puede
configurar el firewall, no arranca. Docker rootless u otros motores pueden requerir adaptar
esta configuración; no se elimina la protección para hacerlos funcionar.

## Uso

Introduce un nombre de dominio, no una URL ni una IP. La auditoría pública no requiere
registro. Se limita a DNS, TLS y GET HTTP(S) ordinarios sobre puertos 80/443.
Para DKIM, indica un selector; sin él el resultado es **No verificable**.

Los informes incluyen estado, gravedad, evidencia, explicación, consecuencias,
recomendaciones y documentación. La nota y su cobertura se muestran por separado.
Los informes tienen enlaces aleatorios sin listado público y caducan a los 7 días.
El enlace es una capacidad de acceso: quien lo conoce puede consultar el informe.

Herramientas: `/herramientas/{dns,spf,dmarc,dkim,ssl,cabeceras-http}/`.
Páginas informativas: `/sobre-nosotros/`, `/privacidad/`, `/aviso-legal/`, `/codigo-abierto/`.
Todo permanece `noindex` y `robots.txt` bloquea rastreo en esta fase. El build genera
HTML estático inicial y sitemap sin informes, con origen local por defecto.
Los textos legales son **borradores**, no documentos listos para publicación.

## Desarrollo y pruebas

Requiere Python 3.13, uv y Node 24. Dependencias fijadas en `uv.lock` y `package-lock.json`.

```bash
uv sync --frozen
uv run --env-file .env python backend/manage.py collectstatic --noinput
uv run pytest -q                     # SQLite, pruebas rápidas; red simulada
uv run ruff check backend tests
npm ci --prefix frontend
npm run build --prefix frontend
cd frontend
npx playwright install chromium
npm test                            # Navegador escritorio y móvil; API simulada
```

Pruebas PostgreSQL: definir `TEST_POSTGRES=1`, `POSTGRES_HOST`, `POSTGRES_PORT`,
`POSTGRES_PASSWORD` y ejecutar `uv run --env-file .env pytest -q`.
El rol de pruebas necesita CREATEDB para la base desechable `test_auditor`.
**El rol Docker de la aplicación no tiene ese permiso**. No ejecutar tests contra producción.
La integración continua tiene su PostgreSQL efímero y prueba el arranque de Compose y aislamiento.
La CI está escrita, pero no se ha ejecutado remotamente: no hay remoto publicado.

## Operación y privacidad

- 1 auditoría concurrente global, cola máxima 20; consultas limitadas a 5/IP/hora.
- Límite general 300 peticiones/IP/minuto; formulario 3/IP/hora; nginx limita ráfagas.
- Caché 15 minutos sin alargar indefinidamente resultados reutilizados.
- Cada categoría tiene presupuesto de 60 consultas/35 segundos y corte de proceso a los 40 segundos.
- Hasta 3 redirects, 64 KiB de cuerpo HTTP; se valida **cada** destino y se fija la IP de conexión.
- IPv6 no global y mecanismos de traducción bloqueados por aplicación; IPv6 de salida deshabilitado
  en el namespace Docker para evitar eludir el firewall IPv4. Sitios solo IPv6 pueden ser no verificables.
- No se almacenan IP en claro. Límites mediante HMAC por ventana temporal; logs de acceso desactivados.
- Solo correo y servicio de interés, consentimiento versionado y código de eliminación.
- No se envían emails ni presupuestos; no hay precios ni pagos codificados.
- Estadísticas en Django Admin y exportación con `python manage.py export_metrics --period week|month`.
- Retención: informes 7 días, intereses 90 días, métricas 400 días. Vista previa de limpieza:
  `docker compose exec api python manage.py purge_expired`.
  La eliminación efectiva requiere la ejecución explícita con `--apply`; no hay tarea recurrente instalada.

Antes de una futura publicación: revisar textos legales/datos del titular, retención automática,
backups y restauración, separación adicional de permisos de migración, TLS del frontend,
cuotas operativas y prueba de aislamiento en el host de destino. Véase [SECURITY.md](SECURITY.md).

## Documentación

- [Plan y preflight de soluciones existentes](docs/PLAN.md)
- [Arquitectura y modelo operativo](docs/ARCHITECTURE.md)
- [Alcance y limitaciones honestas](docs/CHECKS.md)
- [API](docs/API.md)
- [Verificación](docs/VERIFICATION.md)
- [Licencias de dependencias](docs/LICENSES.md)
- [Cambios](CHANGELOG.md)
