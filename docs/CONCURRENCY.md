# Concurrencia y límites operativos

La web estática se sirve con Nginx; las auditorías se ejecutan fuera de la API. No se ha certificado una capacidad general de peticiones/segundo.

## Cambios
- Tres réplicas del worker por defecto. Cada una tiene su señal de salud en su propio `/tmp` y ejecuta una categoría a la vez. El RPC conserva cuatro permisos.
- Claims PostgreSQL con `SELECT FOR UPDATE SKIP LOCKED`, token de propietario y lease de 120 segundos. Red fuera de transacciones. Progreso renueva el lease; un propietario caducado no puede renovar ni terminar. La recuperación marca fallo, no repite escaneos.
- Veinte slots de admisión, reclamados con bloqueo de fila; se liberan junto con el estado terminal. Compatibilidad con auditorías anteriores sin slot mediante Gate. No insertar trabajos directamente fuera de la API en producción.
- Métricas con incrementos SQL atómicos. Conexiones API reutilizadas durante 60 segundos y comprobadas antes de reutilización.
- PDF: caché privada por proceso, máximo 8 MiB / 32 entradas y TTL 60 segundos. Single-flight por clave dentro del proceso. Siempre se comprueba disponibilidad/estado antes de servir bytes. La clave incluye idioma y datos renderizados. No se comparte entre procesos ni contenedores: hasta una generación por proceso sigue siendo posible. HTTP mantiene `no-store`.
- RPC saturado: respuesta 503 de mejor esfuerzo sin tareas adicionales; bajo presión extrema puede cerrar sin respuesta completa. El cliente debe tratarlo como fallo, nunca como análisis correcto. Las tareas admitidas se supervisan con JoinSet.

## No confundir optimización con quitar protecciones
La limitación distribuida sigue escribiendo en PostgreSQL. No se sustituye por contadores locales ni se aumentan cupos sin medir. La generación inicial de PDF sigue siendo síncrona. No se ha activado ninguna purga de auditorías, límites ni backups; requiere política de retención. El caché temporal solo afecta bytes derivados.

## Despliegue
Validar primero con PostgreSQL real, Rust y CI. Crear backup y verificar restauración. Evitar tráfico de nuevas auditorías durante mantenimiento, vaciar cola, detener API/worker antes de migrar; no mezclar workers antiguos y nuevos. Migrar, arrancar API y las tres réplicas; comprobar salud de cada réplica. La migración no borra auditorías. No deshacerla automáticamente sobre datos activos.

## Validación
`uv run pytest -q`: SQLite para unidad; con `TEST_POSTGRES=1`, `POSTGRES_HOST`, `POSTGRES_PORT` y credenciales de una base desechable se incluyen admisión concurrente normal/legada, claims únicos y métricas. Nunca apuntar las pruebas a la base activa. Queda pendiente medir carga sostenida con p95/p99, memoria y errores antes de anunciar capacidad pública.
