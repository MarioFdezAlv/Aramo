<div align="center">

# Aramo

### Entiende tu web y tu correo. Decide qué mejorar.

**Revisión gratuita de configuración pública · Resultados comprensibles · Informe PDF**

*fecho n’Asturies*

[Qué revisa](#qué-revisa) · [Cómo funciona](#cómo-funciona) · [Instalación](#instalación-local) · [Documentación](#documentación) · [Licencia](#licencia)

</div>

![Identidad de Aramo: DNS, SPF, DKIM, DMARC, TLS y HTTP](frontend/public/social/aramo.png)

> **En desarrollo.** El repositorio incluye la aplicación y un perfil de despliegue público,
> pero eso no significa que exista una instancia pública operativa. El dominio, los datos
> legales, el correo y la validación del servidor definitivo deben completarse antes del lanzamiento.

## Seguridad sin una sopa de siglas

Aramo ayuda a entender la configuración de un dominio sin tener que ser especialista.
Introduce un dominio y obtén una revisión conjunta de web y correo, explicaciones,
evidencias y recomendaciones para decidir qué merece atención.

El análisis gratuito es el punto de partida. La propuesta de servicio profesional permite
resolver un problema concreto o acordar una revisión más amplia: **sin confundir un escaneo
externo con una auditoría integral y sin contratar nada automáticamente**.

## Qué revisa

- **Cómo encuentran tu web y tu correo:** registros DNS, resolución y señal de validación DNSSEC.
- **Quién puede enviar correo con tu dominio:** SPF, DMARC y DKIM cuando se proporciona un selector.
- **Configuración de recepción de correo:** MX, MTA-STS y TLS-RPT, dentro de los límites documentados.
- **La conexión con tu web:** certificado, nombre del dominio, caducidad y negociación TLS.
- **Instrucciones de protección para el navegador:** HTTPS, redirecciones y cabeceras HTTP.

El formulario ejecuta **todas las categorías disponibles**. Las páginas temáticas existentes
explican comprobaciones concretas, pero sus formularios también solicitan el análisis completo.

Consulta el alcance exacto en [comprobaciones y limitaciones](docs/CHECKS.md).

## Cómo funciona

1. **Introduce un dominio propio o autorizado**, sin ruta ni puerto.
2. **Consulta el resumen:** resultados que revisar, comprobaciones inconclusas y cobertura.
3. **Abre los detalles cuando los necesites:** explicación, posibles consecuencias,
   recomendaciones y evidencias técnicas.
4. **Descarga el PDF** con portada, índice y resultados para conservarlo o compartirlo.
5. Si necesitas ayuda, **consulta un problema concreto o acuerda una revisión más amplia**.
   El formulario guarda el interés en el panel privado; no envía correos ni contrata servicios.

### Lo que no promete

- Una puntuación alta **no certifica seguridad** ni ausencia de vulnerabilidades.
- Una recomendación **no demuestra que haya ocurrido un ataque**.
- Un fallo de conexión puede impedir una comprobación; no prueba por sí solo un fallo del dominio.
- Sin selector DKIM, esa comprobación queda como **no verificable**.
- Las pruebas no cubren por sí solas contraseñas, permisos internos, copias de seguridad,
  lógica de negocio ni toda la infraestructura de una empresa.
- Las revisiones con acceso y las pruebas avanzadas requieren autorización y alcance acordado;
  **no forman parte del escaneo público automático**.

## Idiomas y accesibilidad

- **Interfaz en 17 idiomas:** castellano, catalán/valenciano, gallego, euskera, asturiano,
  aranés, inglés, francés, portugués, alemán, italiano, neerlandés, polaco, árabe,
  chino simplificado, japonés y coreano.
- Selector con búsqueda, navegación por teclado y disposición RTL para árabe.
- Hallazgos técnicos y PDF en **nueve idiomas**: castellano, catalán, gallego, euskera,
  asturiano, aranés, inglés, francés y portugués.
- En los demás idiomas, los hallazgos web se presentan en castellano y el PDF en inglés,
  con aviso visible. Las traducciones no cuentan con revisión lingüística nativa completa.
- Diseño adaptable a móvil y escritorio. PDF con fondo blanco para impresión.

## Arquitectura

**React + TypeScript + Vite** · **Django + Django REST Framework** · **PostgreSQL** · **Rust scanner (`engine/`)** · **Docker Compose**

```text
Aramo/
├── frontend/          Interfaz, idiomas, páginas estáticas y pruebas de navegador
├── backend/
│   ├── audits/        Solicitudes, cola, progreso y límites de uso
│   ├── scanners/      Comprobaciones de DNS, correo, TLS y HTTP
│   ├── reports/       Informes PDF y traducciones técnicas
│   ├── leads/         Contacto y gestión de solicitudes
│   └── monitoring/    Métricas operativas agregadas
├── engine/            Motor y RPC nativo del escáner en Rust
├── infrastructure/    Imágenes, proxy, aislamiento y despliegue
├── tests/             Pruebas del backend y de integración
└── docs/              Arquitectura, alcance y guías operativas
```

El escáner se ejecuta separado de la base de datos. Se limitan destinos de red, tiempos,
consultas y tamaño de respuestas. **No se monta el socket Docker dentro de la aplicación.**

## Instalación local

Requiere Docker Engine y Compose v2, con permisos para acceder al daemon.
Clona el proyecto en la carpeta que prefieras, sin depender de rutas del equipo del autor:

```bash
git clone https://github.com/MarioFdezAlv/Aramo.git
cd Aramo
```

Ejecuta los siguientes comandos desde esa carpeta:

```bash
# Solo en la primera instalación, si no existe .env:
python3 infrastructure/init_env.py

# Antes de arrancar, ajusta .env a tu servidor:
# LAN_IP, TAILSCALE_IP y ALLOWED_HOSTS.
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 180
docker compose ps
```

**No reutilices direcciones de otra instalación.** El perfil local publica interfaces
explícitas; si utilizas Tailscale, su dirección debe estar disponible antes del arranque.
`init_env.py` no sobrescribe un `.env` existente. No compartas ese archivo ni sus secretos.

- Web local: <http://localhost:8090>.
- Administración: <http://localhost:8091/admin/>; requiere una cuenta de administrador.
- API, base de datos y escáner no publican puertos propios en este perfil.
- Los servicios persistentes usan `restart: unless-stopped`; Docker debe arrancar con el sistema.
- El escáner requiere poder configurar su firewall aislado. No elimines esa protección
  para adaptar el proyecto a otro motor o a Docker rootless.

```bash
# Aplicar cambios de código:
docker compose up -d --build

# Consultar estado y logs:
docker compose ps
docker compose logs --tail=50

# Crear una cuenta de administración:
docker compose exec api python manage.py createsuperuser

# Detener sin borrar los volúmenes de datos:
docker compose down
```

No añadas `-v` al último comando si quieres conservar los datos.

## Despliegue público

No expongas directamente el entorno local como si fuese producción.

- Sigue la [guía de lanzamiento](docs/LAUNCH.md): dominio, HTTPS, datos legales,
  configuración comercial, copias y restauración en el destino.
- El formulario registra interés y descripción en el panel privado, sin enviar correos.
- En esta fase no se muestran precios ni se ofrecen contrataciones.
- La indexación está desactivada por defecto. Consulta la [guía SEO](docs/SEO.md)
  para activarla únicamente en una instalación pública verificada.
- Los informes y la API se excluyen de la indexación. Esto **no sustituye la autenticación**.

## Privacidad y uso responsable

Usa Aramo únicamente sobre dominios propios o autorizados. El análisis realiza consultas
DNS y conexiones TLS/HTTP(S) acotadas; no es una herramienta para explotar aplicaciones.

Los informes utilizan enlaces aleatorios y caducan a los siete días. **Quien tenga el enlace
puede acceder al informe:** evita compartirlo si contiene información que no deseas difundir.
La purga física y la retención de copias requieren configurar y verificar los procesos operativos.

Se aplican límites de uso mediante identificadores HMAC, sin almacenar la IP en claro para
esa finalidad. El resolver DNS y el servidor analizado pueden observar las consultas o conexiones.

Consulta [SECURITY.md](SECURITY.md) antes de desplegar o comunicar una vulnerabilidad.

## Panel privado y validación de interés

Consulta [la fase de interés y acceso al administrador](docs/INTEREST-PHASE.md).
El panel muestra recuentos agregados y solicitudes; no rastrea usuarios únicos.

## Desarrollo y pruebas

Requiere **Python 3.13**, **uv** y **Node.js 24**. Las dependencias se fijan en sus lockfiles.

```bash
uv sync --frozen
uv run --env-file .env python backend/manage.py collectstatic --noinput
uv run pytest -q
uv run ruff check backend tests

npm ci --prefix frontend
npm run build --prefix frontend
npm run test:seo --prefix frontend
cd frontend
npx playwright install chromium
npm test
```

Las pruebas de navegador usan respuestas simuladas: no sustituyen una prueba de extremo a
extremo en el servidor definitivo. Las pruebas PostgreSQL requieren `TEST_POSTGRES=1`,
conexión a una instancia de pruebas y un rol con permiso para crear su base desechable.
**No ejecutes las pruebas contra producción.**

## Documentación

- [Arquitectura](docs/ARCHITECTURE.md)
- [Qué se comprueba y qué queda fuera](docs/CHECKS.md)
- [API](docs/API.md)
- [Preparación del lanzamiento](docs/LAUNCH.md)
- [SEO e indexación](docs/SEO.md)
- [Traducciones](docs/TRANSLATIONS.md)
- [Verificación](docs/VERIFICATION.md)
- [Licencias de dependencias](docs/LICENSES.md)
- [Historial de cambios](CHANGELOG.md)

## Licencia

Aramo se distribuye bajo **GNU AGPL-3.0-only**. Puedes estudiar, modificar y
redistribuir el código respetando las condiciones de [LICENSE](LICENSE).
Los componentes de terceros conservan sus respectivas licencias;
consulta [el inventario](docs/LICENSES.md).

### Versión oficial y contribuciones

La versión oficial la mantiene el responsable del proyecto. Publicar el código no
concede permisos de escritura sobre este repositorio: puedes adaptar tu propia copia
y proponer cambios mediante una pull request, pero su incorporación requiere la
aprobación del mantenedor. Una copia modificada no constituye una versión oficial de Aramo.

---

<div align="center">

**Aramo · fecho n’Asturies**

Revisar con criterio. Explicar con claridad. Corregir lo que importa.

</div>
