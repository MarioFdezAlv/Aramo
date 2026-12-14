# Revisión de utilidad — 2026-12-09

Reproducción de google.com con el motor local: 87/100, cobertura 91%, 25 hallazgos evaluables de 27. No se afirma que coincida con un informe previo servido por Docker.

Fallo confirmado y corregido: SPF reutilizaba el validador de hostname web y rechazaba `_spf.google.com`. Se permite el guion bajo solo en nombres DNS de SPF, conservando las restricciones de host/red del transporte. Se añaden pruebas de regresión. No se ha modificado la fórmula para favorecer Google.

Otros resultados observados: DNSSEC AD=0, varias cabeceras no observadas, servidor gws visible y HTTP terminando en HTTP. Esto describe las respuestas obtenidas, no la seguridad global de Google. DKIM sin selector y protocolos TLS legacy son no verificables, no errores puntuables.

## Prioridades propuestas (no implementadas aún)

1. Perfiles web/correo/ambos/dominio sin uso: evitar penalizar ausencias intencionadas; Null MX y SPF de no envío deben tener tratamiento coherente.
2. Separar configuración corregible, recomendaciones opcionales y evidencia inconclusa; notas por categoría y cobertura. Versionar metodología y caché al cambiarla, sin comparar notas de versiones distintas.
3. DMARC: herencia por dominio organizativo con PSL mantenida y autorizaciones de informes externos. Reutilizar biblioteca mantenida, límites DNS existentes y pruebas antes de ampliar.
4. SPF: no tratar softfail como fallo universal; distinguir validación estática de evaluación por mensaje. Errores DNS/transitorios nunca deben convertirse en sintaxis inválida.
5. CSP: parser y pruebas para nonce/hash/strict-dynamic, políticas múltiples y report-only; no concluir debilidad solo por unsafe-inline. Referrer-Policy ausente no equivale a falta de protección predeterminada del navegador.
6. TLS/correo: coherencia MX con política MTA-STS, www frente a dominio raíz, CAA como recomendación contextual. Cookies observadas y atributos Secure/HttpOnly/SameSite con interpretación por uso, sin calificar cookies funcionales como vulnerabilidades por defecto.
7. Valor de servicio: agrupar causas comunes, indicar acceso/proveedor necesario, recomendar verificación antes/después, distinguir trabajos que requieren inventario interno del cliente.

Evitar: escaneo de puertos o vulnerabilidades intrusivas sobre cualquier dominio, brute-force de selectores, listas negras opacas, multiplicar pruebas triviales para subir una nota, y prometer certificar seguridad o entregabilidad.

La cobertura externa no detecta phishing, contraseñas débiles, MFA ausente, backups fallidos ni lógica de negocio. La propuesta debe ser revisión de configuración pública y ayuda para corregirla, no auditoría integral.
