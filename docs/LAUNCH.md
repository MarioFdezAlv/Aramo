# Preparación del lanzamiento

Revisión: 2026-12-20. **Despliegue local operativo; publicación pública no autorizada
ni certificada lista.** La fase vigente está en [INTEREST-PHASE.md](INTEREST-PHASE.md):
análisis gratuito e interés opcional, sin tarifas, contratación ni envío de correos.
Agent y monitorización recurrente de clientes siguen fuera del alcance.

## Verificado

- Migración local del scanner a Rust: commit 7550905; contrato privado /scan y siete
  categorías. Evidencias y límites en [ENGINE-PLAN.md](ENGINE-PLAN.md).
- API, base de datos y scanner saludables el 2026-12-20; worker en ejecución, sin
  healthcheck propio. No confundir proceso activo con procesamiento efectivo.
- Configuración local: DEBUG=False en settings; TEST_POSTGRES ausente; CONTACT_ENABLED=0.
  PUBLIC_SITE_FILE ausente: no existe aún configuración pública desplegada.
- Copia privada `backups/readiness-20261220.dump`, permisos 0600, ignorada por Git;
  restauración con infrastructure/backup.py --verify completada en PostgreSQL temporal
  sin red. Contenedor temporal eliminado. La base activa no fue restaurada/modificada.
- La copia anterior es LOCAL: no acredita backup externo, periodicidad ni recuperación
  completa del host, configuración o certificados. No borrar hasta decidir retención.

## Pendientes ejecutables, por prioridad

1. Añadir comprobación de vida/progreso del worker; verificar detección de bloqueo de cola.
2. Revisar la retención del entorno local antes de automatizar borrados: actualmente
   no hay servicio retention local. No ejecutar purgas reales sin confirmación.
3. Ampliar el benchmark inicial del RPC completo a red controlada, concurrencia y
   más repeticiones. La muestra actual es puntual; no extrapolarla a capacidad pública.
4. Ampliar paridad y pruebas adversariales del RPC, DNS, IPv6/IDNA y límites del parser;
   conservar diferencias conservadoras documentadas, no relajar SSRF para pasar tests.
5. Completar accesibilidad con lector de pantalla, zoom/alto contraste, traducciones
   y estados no cubiertos por la sonda inicial; no tratarla como certificación WCAG.

## Decisiones/datos del titular antes de Internet

- Dominio/origen HTTPS y servidor destino, identidad pública, contacto operativo y
  textos legales revisados. No inventar datos ni activar servicios de correo.
- Confirmar comportamiento del perfil público para la fase de interés; revisar que
  no reaparezcan tarifas o una oferta de contratación por usar configuración histórica.
  El esquema admite `offers: []`; no es obligatorio inventar ofertas.
- Destino de backup externo, periodicidad/retención y responsable de alertas.
- Autorización explícita de publicación. Mantener noindex hasta cerrar la checklist.

## Verificación en el destino público (todavía pendiente)

- Proyecto/volumen separados del local; DNS, HTTPS, renovación y puertos verificados.
- Auditoría autorizada desde navegador: cola → resultados → PDF → interés opcional,
  con límites antiabuso, errores y caducidad; sin precios ni envío de correo.
- Administración, DB y scanner inaccesibles desde Internet; aislamiento y cabeceras
  de proxy comprobados en runtime, no solo en YAML.
- Worker y retención saludables tras reinicio; restauración externa y recuperación
  de configuración verificadas. No restaurar sobre datos activos para probar.

La antigua guía se conserva como [archivo histórico](LAUNCH-HISTORICAL-2026-11-26.md),
no como instrucciones actuales. No usar sus tarifas ni afirmaciones de acceso obsoletas.
