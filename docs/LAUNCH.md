> Estado histórico: para la fase actual sin precios ni correo, consulta [INTEREST-PHASE.md](INTEREST-PHASE.md). GitHub y Docker ya están disponibles; los bloqueos antiguos de estos documentos no describen el estado actual.

# Preparación del lanzamiento — 2026-11-26

**Estado: candidato preparado, NO desplegado ni certificado listo para producción.**
El acceso al daemon Docker está denegado para el agente. HTTPS real, flujo con escáner
en contenedores y restauración de copia necesitan verificación en el servidor destino.
Los datos comerciales del titular aún no se han proporcionado.

## Qué se ha cerrado

- Un único documento público configura contacto, tarifas, repositorio y páginas legales.
  La web y el PDF usan las mismas tarifas. Ningún precio inventado.
- En modo público la asistencia contacta directamente por `mailto:`: no cobra,
  no envía notificaciones automáticamente ni almacena nuevas solicitudes de interés.
  El endpoint antiguo de alta devuelve 410; la eliminación de datos previos permanece.
- Producción rechaza claves débiles, hosts comodín, configuración de test, contenido
  incompleto y ausencia de HTTPS. La UI pública no presenta el borrador local si falla
  la carga de configuración.
- Caddy gestiona TLS; solo publica 80/443. Frontend, API, DB y administración no tienen
  puertos publicados. Caddy sobrescribe la IP del cliente antes de los límites de uso.
- Retención en proceso separado cada hora: auditorías 7 días, intereses 90 días,
  buckets caducados y métricas 400 días. No se ha instalado ningún cron del host.
  La limpieza física puede demorarse hasta una hora; backups tienen retención propia.
- Backup privado con verificación opcional de restauración en PostgreSQL temporal
  sin red. Nunca restaura sobre la base activa.
- CI usa puertos loopback, no las IP particulares de la LAN/Tailscale del desarrollador.

## Datos que debe completar el titular

Copiar `infrastructure/public-site.example.json` a `infrastructure/public-site.json`
(ignorado por Git). **Todo el documento se sirve públicamente. No admite secretos.**

- `origin`: origen HTTPS real, sin ruta; `owner`: identidad pública del titular;
  `email`: contacto público operativo; `repository`: código fuente publicado en HTTPS.
- `offers`: 1–20 objetos con `title`, `price` y `scope`. Indicar en el precio el tratamiento
  de impuestos y si es fijo o «desde»; en el alcance qué incluye, límites, exclusiones,
  acceso necesario, comprobación posterior y condiciones de soporte. No prometer
  reparación de cualquier problema por una tarifa indiscriminada.
- `pages`: párrafos finales para sobre-nosotros, privacidad, aviso-legal y codigo-abierto.
  Cubrir identidad/contacto, condiciones de contratación y tratamiento de datos real:
  dominios/resultados, enlaces por UUID accesibles a su poseedor, caducidad, HMAC de IP,
  consultas DNS externas, proveedores de alojamiento/correo, derechos y conservación
  de backups. El formulario antiguo solo existe en modo local.

Los textos suministrados y las tarifas se muestran como español; interfaz en 17 idiomas.
Resultados técnicos y PDF siguen en español. Traducciones sin revisión nativa.
La validación comprueba estructura, **no garantiza suficiencia jurídica ni autenticidad**.
No hay pagos online: aceptación del encargo, factura y pago se gestionan directamente.

## Despliegue candidato (no ejecutado)

Usar un servidor dedicado o verificar antes que 80/443 no alojan otros servicios.
Docker Compose >=2.24.4; dominio apuntando a ese host, puertos 80/443 accesibles.
No ejecutar este perfil sobre el stack local con el mismo nombre de proyecto.

```bash
cd /home/mario/Aramo
# Genera .env SOLO si todavía no existe; nunca reemplazar secretos existentes.
python3 infrastructure/init_env.py
export COMPOSE_FILE=docker-compose.yml:infrastructure/compose.production.yml
export COMPOSE_PROJECT_NAME=aramo-production
export PUBLIC_HOST=tu-dominio-real
export ACME_EMAIL=tu-correo-operativo
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 240
docker compose exec -T api python manage.py check --deploy
```

Los valores ilustrativos del ejemplo deben sustituirse; no son datos de Aramo.
No publicar `docker compose config` sin `--quiet`: puede imprimir secretos.
La base pública usa `aramo_production_postgres_data`, separada de la base local.
El proyecto público usa también redes y almacenamiento TLS propios. Mantener copias
de `.env` y certificados en un destino protegido, separado de la máquina.
La administración HTTP está cerrada: no abrir `/admin/` para conseguir acceso.

## Puerta de salida: verificar en el destino

1. HTTP redirige a HTTPS, certificado válido y renovación operativa. Sitio carga sin
   contenido local; contacto abre el correo correcto; repositorio accesible.
2. Auditar un dominio propio/autorizado desde navegador sin mocks: cola → resultados
   → PDF con las tarifas reales; comprobar fallos de entrada, 429 y caducidad.
3. Verificar que distintas IP tienen cuotas independientes y que enviar X-Client-IP
   falso no las evita. DB/scanner/admin inaccesibles desde Internet; aislamiento del
   escáner y bloqueo de redes privadas según `SECURITY.md`.
4. `retention` saludable; reinicio no pierde datos; worker procesa tras reiniciar.
   `/api/health/` prueba DB, no garantiza que el worker esté procesando.
5. Crear y probar copia con el MISMO COMPOSE_FILE/proyecto del despliegue:

   ```bash
   python3 infrastructure/backup.py backups/primera-copia.dump --verify
   ```

   El comando crea una base temporal sin red y la elimina al terminar; si falla,
   devuelve error. Un dump interrumpido conserva sufijo `.partial`. No acredita
   recuperación de archivos/TLS, solo la restauración de la base de datos.
   Configurar copia periódica y destino fuera del servidor, retención y acceso privado.
   No hay programación ni destino offsite inventados por el agente.
6. Definir revisión de errores/cola y quién responde a contactos; límite de gasto,
   capacidad de trabajos manuales y política de soporte. Empezar con beta limitada.

El sitio conserva **noindex** hasta validar todo lo anterior: es deliberado. Para
abrir indexación hay que revisar robots/meta y mantener informes/API fuera de índices.
No se han publicado repositorios, abierto puertos ni contratado servicios.

## Verificación realizada en desarrollo

- Backend: 94 pruebas pasan; 3 de integración PostgreSQL omitidas sin servidor de prueba.
- Ruff y compilación Python correctos; build local y público correctos; 17 × 156 entradas
  de traducción verificadas. No se han cambiado dependencias.
- Las 10 pruebas Playwright existentes pasan con API simulada.
- Navegador sobre build público: tarifas/contacto en es/en/ar, 1280 y 390 px; textos
  públicos y repositorio correctos; sin overflow ni errores JS. Si falla `/api/site/`,
  muestra indisponibilidad y no expone la interfaz local. Datos comerciales simulados.
- Merge de Compose público y CI validado sin imprimir secretos; ningún puerto de
  frontend publicado en producción; escáner sigue sin credenciales de DB/Django.
- `check --deploy` con configuración pública de prueba: sin errores; quedan W005
  (HSTS para subdominios) y W021 (preload). No se fuerzan sin conocer los subdominios
  del titular ni inscribir el dominio. El host principal sí configura HSTS y cookies Secure.
- **No verificados:** arranque Docker real, sintaxis cargada por Caddy/nginx en sus
  imágenes, certificados reales, aislamiento runtime del nuevo perfil, envío de correo
  por el cliente, copia/restauración ejecutada, recuperación y operación en destino.

### Documentación oficial

- [Caddy Automatic HTTPS](https://caddyserver.com/docs/automatic-https)
- [Compose merge / override](https://docs.docker.com/reference/compose-file/merge/)
- [Django deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/)
