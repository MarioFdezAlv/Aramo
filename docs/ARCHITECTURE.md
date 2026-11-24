# Arquitectura y decisiones

## ADR-001: PostgreSQL como cola

Una sola auditoría activa es suficiente para un lanzamiento pequeño. La cola persiste en
`audits_audit`. La API serializa admisiones mediante un registro `Gate` bloqueado y limita
el total activo a 20. El worker mantiene un advisory lock de PostgreSQL durante su vida:
un segundo worker falla al arrancar. No se instala Celery/Redis innecesariamente.
Si se amplía la escala, migrar a una cola dedicada conservando el contrato del motor.

Los procesos no reanudan trabajos interrumpidos: al tomar el bloqueo, el worker los marca
fallidos para que el usuario decida repetir. Las solicitudes esperando más de 30 minutos
caducan al ser recogidas. No hay auditorías periódicas ni planificador.

## ADR-002: escáner sin base de datos

```text
Navegador → nginx (loopback:8090) → API → PostgreSQL
                                      ↑
                                    worker → escáner → DNS/HTTP/TLS públicos
nginx admin (loopback:8091) → Django Admin
```

Red `data` interna: DB/API/worker. Red `control` interna: worker/escáner.
Red `egress`: escáner. Red `web`: frontend/API. Sin host networking ni Docker socket.
El escáner solo conoce su token de servicio; no dispone de claves Django ni de PostgreSQL.
El firewall rechaza rangos privados, loopback externo, link-local, CGNAT, multicast,
documentación, benchmark y reservados. Solo permite DNS hacia resolutores explícitos y
TCP 80/443 público. IPv6 se deshabilita en ese namespace.
El arranque inicial necesita NET_ADMIN; `setpriv` elimina capacidades y baja UID/GID a 10001
antes de ejecutar Python. La API y el worker arrancan directamente como no root.

Cada categoría se ejecuta en un proceso separado con tiempo máximo absoluto. El servicio
del escáner es secuencial, limita entrada a 2 KiB y no publica ningún puerto en el host.
La comunicación privada worker/escáner utiliza un token distinto de otras credenciales.

## ADR-003: destinos fijados, no solo filtrados

`domain_name` no acepta URLs, IPs, puertos, rutas, credenciales o nombres internos.
`DNS.addresses` comprueba toda la respuesta A/AAAA. HTTPX conecta a una IP literal validada,
manteniendo Host/SNI originales y verificando certificados. No hereda proxies del entorno.
Cada redirección vuelve a normalizar/validar/resolver y fijar destino. TLS usa sockets a
IP literal y comprueba el peer efectivo. No se pasan entradas a comandos de shell.

## ADR-004: datos mínimos

Los informes no son públicos por listado ni por índice, pero no tienen autenticación:
su UUID aleatorio permite leerlos. La reutilización de caché crea un nuevo enlace.
No se indexan API, PDF ni resultados. Los datos introducidos se escapan por React;
el PDF escapa el marcado antes de pasarlo a ReportLab.
Las métricas tienen fecha/clave/recuento/tiempo, no dominio, correo ni IP.
Los límites guardan HMAC, no IP. No se confía en X-Forwarded-For; nginx sustituye
X-Client-IP y el API solo confía en él en la red privada configurada.

## ADR-005: publicación separada

Nada se publica en GitHub, en un dominio ni fuera del loopback. No hay acciones CI de despliegue,
credenciales de producción ni automatizaciones de Discord. La cuenta de app PostgreSQL
no es superusuario y no puede crear roles ni bases de datos. Los cambios de producción
futuros necesitarán una identidad y aprobación separadas. No se ha tocado Concertia.
