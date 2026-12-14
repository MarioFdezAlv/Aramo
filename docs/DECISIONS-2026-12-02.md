# Decisiones confirmadas para el lanzamiento

- Aramo es la marca personal. Clientes: empresas, autónomos y particulares.
- Dominio sin contratar; producción irá en otro servidor aún por identificar.
- `tecnicos@aramo.com` es SOLO una dirección propuesta: no se acredita propiedad,
  existencia ni recepción. No activar envíos ni publicar como contacto operativo.
- Contacto solicitado: formulario que envía correo, no mera lista de interesados.
- Informes compartibles por enlace, caducidad de siete días aceptada.
- Repositorio público pendiente de creación por el titular.
- PDF solicitado en los 17 idiomas, incluyendo hallazgos, con identidad visual de la web.
- Tarifas, identidad legal, alojamiento y transporte SMTP siguen pendientes.

## Formulario preparado

`POST /api/contact/`: CSRF, validación, máximo 2000 caracteres, tres intentos por
hora/IP mediante el limitador existente; destinatario/remitente fijos, visitante
solo en Reply-To. No crea registros Lead ni envía respuestas automáticas al visitante.
El correo queda sujeto a la conservación del proveedor, aún por definir. SMTP 202
solo acredita aceptación por el transporte, no llegada a la bandeja del destinatario.

Configurar privadamente CONTACT_ENABLED=1, CONTACT_TO_EMAIL, DEFAULT_FROM_EMAIL,
EMAIL_HOST, EMAIL_PORT, EMAIL_HOST_USER y EMAIL_HOST_PASSWORD. STARTTLS por defecto;
EMAIL_USE_SSL=1 para TLS implícito. No activar con dirección provisional. El formulario
público devuelve indisponibilidad hasta completar esta configuración.

La política de privacidad y los catálogos deben actualizarse antes del lanzamiento.
La interfaz nueva del formulario está inicialmente en castellano, etiquetada lang=es.
No se han enviado correos reales ni publicado el sitio.

## Avance de implementación (no finalizado)

- PDF: cabecera oscura y burdeos, marca Peachy Rebels, Inter incrustada para cuerpo
  y encabezados, sello asturiano y numeración. Fondo del contenido claro para imprimir.
- Tipos Inter estáticos derivados del WOFF2 ya incluido (fontTools); licencia conservada.
- IMPORTANTE: PDF y hallazgos siguen en castellano. Traducción integral de los 17
  idiomas pendiente; no se ha cambiado el aviso de limitación ni anunciado soporte.
- Formulario y PDF sin revisión visual final en navegador/visor.
- Cambios en código, no reconstruidos en Docker; SMTP real pendiente y desactivado.

## Tarifas propuestas y prioridad de idiomas

El titular autoriza proponer precios para revisión. No habrá proveedor de correo por
ahora: mantener envío desactivado. Se proponen totales de 59 € (corrección puntual),
119 € (correo), 149 € (web básica) y 229 € (combinado), para un dominio y con alcance
acotado. Son borradores, no contratación activa ni tarifas de mercado verificadas.
Catálogos compartidos por `/api/offers/?lang=…` y el PDF local. Producción conserva las
tarifas expresamente aprobadas de PUBLIC_SITE, sin sobrescribirlas por estos borradores.

Prioridad: es, ca (catalán/valenciano), gl, eu, ast, oc (aranés), en, fr, pt.
Traducidos a esos nueve idiomas: precios, alcances, exclusiones, condiciones,
encabezados del PDF y limitación del diagnóstico. El PDF toma `lang` del selector.
PENDIENTE: texto completo de hallazgos del motor y traducción de páginas legales
finales/formulario. Se indica expresamente en el PDF; no se presenta como traducción
completa. Las versiones asturiana/aranesa/euskera requieren revisión lingüística.

## Cierre de la revisión multilingüe y visual — 2026-12-02

Este apartado sustituye los pendientes técnicos de traducción indicados arriba.
- Hallazgos, recomendaciones, explicaciones, consecuencias, diagnósticos generados,
  estados y gravedad traducidos para es/ca/gl/eu/ast/oc/en/fr/pt. Se localizan en la
  presentación (API y PDF), sin reescribir auditorías almacenadas ni cambiar puntuaciones.
- Valores de DNS, cabeceras, claves, URLs y parámetros se conservan; se traducen solo
  las frases generadas conocidas y las partes literales de plantillas explícitas.
- Formulario preparado traducido a los mismos idiomas; envío sigue desactivado sin SMTP.
- PDF blanco también en cabecera, Aramo con mayúscula, Peachy Rebels y sello desplazado
  a la derecha con colores de la web. Inter regular y negrita incrustadas con nombres
  PostScript distintos para evitar colisión. Títulos burdeos, separadores discretos,
  bloques de hallazgos agrupados y tarifas en página separada.
- 151 pruebas backend pasan; tres pruebas PostgreSQL omitidas sin base de prueba.
  Diez pruebas Playwright existentes pasan después de actualizar mocks para `?lang`.
  Compilación correcta. Nueve PDFs de muestra en output/pdf-review; plantilla revisada
  visualmente, sin afirmar revisión lingüística nativa. No se contrató traducción externa
  ni se enviaron dominios o resultados a servicios de traducción.
- Los ocho idiomas restantes conservan interfaz previa y fallback técnico a castellano
  explícitamente avisado. No forman parte del último alcance prioritario de nueve.
- Textos legales finales dependen todavía de titular/alojamiento/correo reales; no se
  considera el borrador local un documento jurídico aprobado.
- No desplegado desde el agente. Aplicar con `sudo docker compose up -d --build`.
