# Comprobaciones y limitaciones de la primera implementación

Esta versión tiene comprobaciones reales, pero no pretende implementar todos los RFC
como un validador exhaustivo. No convertir un fallo de red en una acusación de vulnerabilidad.

- **DNS**: A/AAAA/MX/NS/TXT, falta de resolución web, direcciones no públicas y
  redundancia NS básica. No comprueba propagación en múltiples resolutores ni coherencia
  completa entre todos los servidores autoritativos. Los TXT se limitan en cantidad/tamaño.
- **DNSSEC**: consulta con DO a Cloudflare mediante DoH con TLS verificado. Se informa
  del bit AD de ese resolver validador, no se afirma validación criptográfica local de la
  cadena. SERVFAIL es inconcluso, no prueba por sí solo un DNSSEC roto.
- **SPF**: múltiples registros, sintaxis básica, qualifiers, redes IP, all permisivo,
  ciclos, include/redirect recursivos y límite del recorrido estático. El recorrido estima
  el peor caso; a/mx/ptr/exists/macros dependen del emisor y dan límite No verificable.
  No hay un evaluador completo MAIL FROM/HELO/IP ni un verificador exhaustivo de void lookups.
- **DMARC**: TXT exacto, duplicados, versión/orden/política, porcentaje, alineación y
  formato básico de destinatarios. No resuelve el dominio organizativo mediante PSL ni
  autorizaciones de informes externos. Si falta en un subdominio se informa de la posible
  herencia, no se afirma que el dominio carezca de DMARC.
- **DKIM**: selector conocido, TXT, clave RSA/Ed25519, tamaño de clave y revocación.
  Sin selector: No verificable. No se prueban selectores por fuerza bruta ni firmas reales.
- **MTA-STS/TLS-RPT**: TXT y sintaxis básica; recuperación HTTPS acotada de política MTA-STS.
  No se conecta al puerto SMTP ni se comprueba todo el comportamiento de los MX.
- **MX**: Null MX, registros y resolución de hasta cinco destinos. Un fallo de resolución
  es inconcluso; no se prueba entrega real.
- **TLS**: certificado validado con Rustls/webpki-roots (PEM/DER local mediante X.509), nombre, confianza y caducidad;
  intentos TLS 1.2/1.3. Fallo de negociación no equivale a protocolo desactivado.
  TLS 1.0/1.1: No verificable por el cliente local, sin habilitarlos artificialmente.
  No se comprueba OCSP/CRL ni toda la matriz de cifrados o todos los endpoints A/AAAA.
- **HTTP**: GET HTTPS, redirección desde HTTP, HSTS, CSP, nosniff, frame protection,
  Referrer-Policy, Permissions-Policy e información del servidor. Comprobación de una
  respuesta por URL, no rastreo del sitio. Un 403/500 no demuestra ausencia de cabeceras
  en la aplicación. CSP/Permissions-Policy se revisan con heurísticas, no con un parser
  completo de políticas. Ausencias son recomendaciones de contexto, no exploits confirmados.

## Puntuación v1.0

Cada finding tiene peso explícito 1–3. Factores: Correcto=1, Recomendación=.8,
Advertencia=.4, Error=0. Nota = 100 × suma(peso×factor)/suma(pesos evaluables).
No verificable no participa en la nota, pero reduce cobertura. No aplicable queda
fuera de ambas bases. Si no hay resultados evaluables, nota null. El peso de cada
comprobación se incluye en API/UI. No comparar dos notas sin considerar su cobertura.

## Ampliaciones para completar validación especializada

Resolver herencia DMARC y autorizaciones rua externas; evaluación SPF por mensaje
con límites DNS exactos; comparación autoritativa DNS; DNSSEC local si se necesita
independencia del resolver; IPv6 público en firewall dual-stack y pruebas de protocolo
legacy con cliente adecuado. Estas limitaciones se muestran de forma conservadora
en resultados y no se sustituyen por aprobados ficticios.
