# Fase de validación de interés

Solo análisis gratuito y formulario opcional. No hay tarifas públicas, contratación,
pagos ni envío de correos. Los posibles servicios se presentan como una hipótesis.
El PDF contiene resultados, no tarifas. El endpoint de correo antiguo devuelve 410.

El formulario conserva correo, categoría, descripción (máximo 2000 caracteres),
interés opcional en pagar, fecha y versión de consentimiento. Devuelve un código
para eliminar la solicitud; no guarda ese código en claro. No pedir contraseñas.
Las solicitudes solo son accesibles por usuarios autorizados del administrador.

## Panel privado

El administrador está en la misma web, `http://IP_TAILSCALE_DEL_SERVIDOR:8090/admin/`, accesible desde dispositivos
autorizados de la tailnet. Docker dirige Tailscale y loopback al listener interno 8082; la LAN al 8080, donde nginx rechaza /admin/. La decisión no depende de la IP cliente (Docker puede hacer NAT), ni del Host o de cabeceras enviadas por el visitante. El puerto 8091 se conserva como acceso alternativo en loopback y Tailscale. Sigue exigiendo inicio de
sesión; Tailscale no sustituye la contraseña del administrador. El transporte
entre dispositivos de la VPN está cifrado por Tailscale.
Crear una cuenta con `docker compose exec api python manage.py createsuperuser`
si no existe. No publicar ese puerto en Internet. El perfil de producción
mantiene su propia restricción de puertos y no cambia con esta configuración local.

La portada es el resumen: periodos de 7/30/90 días, gráficas diarias de análisis e intereses, interés en pagar y últimas solicitudes. Modo oscuro fijo. El listado permite buscar correo o descripción y filtrar por interés en pagar, servicio y fecha. No muestra tablas técnicas en la portada.
Son eventos agregados por día, NO usuarios únicos. Recargas y bots pueden sumar.
No hay cookies analíticas, fingerprinting ni identificadores persistentes de visitantes.
Las métricas no guardan correo, dominio o IP. Los límites antiabuso usan HMAC
rotatorio de IP, separado de las métricas. La lista de solicitudes permite filtrar
por interés en pagar y abrir el correo y la descripción.

Retención: solicitudes 90 días, informes 7 y métricas 400. La limpieza se realiza
con `python manage.py purge_expired --apply`; el perfil público tiene servicio
retention. En el perfil local no se promete limpieza automática.
Antes de publicar: completar identidad y textos legales, probar el perfil público,
HTTPS, backups y limpieza; no confundir esta fase con un servicio ya contratable.
