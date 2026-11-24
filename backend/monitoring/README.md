# Ampliaciones futuras (no implementadas)

Las métricas actuales son agregados diarios sin dominio, IP ni correo.
Se pueden agrupar por semanas y meses mediante `export_metrics` y Django Admin.
La futura monitorización de dominios deberá ser otro modelo y cola, con verificación
de titularidad, cuotas y autorización explícita. No reutilizar solicitudes anónimas
como suscripciones ni programar auditorías automáticamente en esta fase.
