# Seguridad y límites de autonomía

## Instalación actual

Solo desarrollo local: loopback, redes Docker separadas y sin credenciales de producción.
No publicar esta instancia ni abrir puertos del router como parte de la fase 1.
No hay registro público ni pagos; Django Admin es el único área autenticada.

## Controles implementados

- Rechazo de IPs privadas/especiales IPv4/IPv6 y formatos ambiguos; sin entradas de URL.
- IP fijada en cada conexión HTTP/TLS y validación por cada redirección contra rebinding.
- HTTPS con validación de confianza/nombre, proxies de entorno deshabilitados.
- Firewall separado para escáner, sin secretos Django/BD ni volúmenes del host.
- Procesos no root después del bootstrap, sin capacidades; límites CPU/memoria/PIDs.
- Límites de cuerpo, consultas, tiempo por operación y tiempo absoluto por categoría.
- Concurrencia global y cola persistente limitada; cuotas por identificador HMAC temporal.
- ORM, ningún shell con entradas, escape React/PDF, CSP local y protección CSRF anónima.
- Informes con UUID aleatorio, caducidad, noindex y no-store; sin listados públicos.
- Contraseñas en .env ignorado por Git y Docker build context, con permisos 0600.
- Cuenta PostgreSQL de aplicación no superusuario; token de escáner independiente.

## Lo que aún debe comprobarse en Docker

El host actual no permite al agente acceder al daemon. Compose valida sintácticamente,
pero el build, arranque y firewall real no se han probado en este host. La CI contiene
pruebas de arranque/aislamiento y debe ejecutarse cuando haya acceso. No confundir
pruebas unitarias del filtro de IP con prueba del firewall en ejecución.

No se ha efectuado una revisión independiente, un pentest ni una certificación.
Faltan pruebas de carga y una política operativa para lanzamiento público.

## Comunicación responsable

Todavía no hay repositorio remoto ni buzón de seguridad público. Para una instalación
local, informar al responsable por un canal privado, sin publicar datos o pruebas contra
sistemas ajenos. Antes de publicar, configurar un contacto de seguridad verificable.

## Futuro entorno de producción

Necesita autorización expresa y credenciales separadas de solo lectura para supervisión.
No dar al asistente Docker socket, sudo general, permisos de borrado de backups ni
credenciales de clientes. Usar CI protegida con aprobación de despliegue, identidades
de migración separadas y backups fuera del alcance del proceso web. No instalar cron,
monitores, notificaciones recurrentes ni automatismos comerciales sin autorización.
