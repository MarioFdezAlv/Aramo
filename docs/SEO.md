# SEO de Aramo

## Estado y alcance (2026-12-08)

Implementado en código, **no desplegado ni enviado a buscadores**. Mientras no haya dominio público, la instalación local mantiene `noindex` y `robots.txt: Disallow: /`. No se utiliza tecnicos@aramo.com como identidad verificada, no se inventan perfiles, opiniones, clientes ni datos del titular.

- HTML prerenderizado legible sin JavaScript para portada y seis comprobadores: DNS, SPF, DMARC, DKIM, SSL/TLS y cabeceras HTTP. React conserva el contenido educativo; no hay cloaking.
- Títulos y descripciones específicos, canónicas absolutas HTTPS, Open Graph/Twitter e imagen social propia.
- Enlaces internos, jerarquía de encabezados y microdatos WebPage/BreadcrumbList. Sin scripts inline ni relajación de CSP. Estos tipos no garantizan resultados enriquecidos.
- 63 URLs candidatas: siete páginas en castellano, catalán/valenciano, gallego, euskera, aranés, asturiano, inglés, francés y portugués. Las demás opciones de interfaz siguen disponibles pero no se promueven hasta tener contenido técnico completo.
- Idiomas mediante `?lang=xx`; español usa URL limpia. Nginx entrega el HTML del idioma solicitado antes de ejecutar JavaScript. Hreflang recíproco y x-default; asturiano está en sitemap y enlaces, pero no se emite `hreflang=ast` porque Google documenta códigos ISO 639-1 de dos letras.
- Sitemap generado solo con páginas públicas elegibles; no incluye informes, PDFs, API, identificadores ni textos legales provisionales.
- Informes/API: noindex en servidor y en la aplicación. `noindex` **no es control de acceso**: los informes continúan compartibles mediante su enlace aleatorio según el modelo acordado.
- Redirecciones a barra final, 404 HTTP reales en Nginx (no portada con 200 para rutas inexistentes), gzip, precarga de Inter y caché de assets. No se afirma una puntuación Lighthouse ni Core Web Vitals no medida.

## Activación en el servidor definitivo

Primero completar y verificar `docs/LAUNCH.md`, dominio real, HTTPS, datos públicos y formulario/correo. Los textos legales siguen necesitando titular real. No publicar la instalación de desarrollo ni activar indexación para una web que falle al cargar `/api/site/`.

1. Configurar `PUBLIC_HOST` con el dominio que se controla, `ACME_EMAIL`, secretos y `infrastructure/public-site.json` siguiendo la guía de lanzamiento. El origen público en ambos lugares debe coincidir; elegir una sola variante con/sin www.
2. Mantener `SEO_INDEXABLE=false` durante las pruebas públicas. Cuando todo esté revisado, fijar `SEO_INDEXABLE=true` en el entorno de despliegue. Es una opción de **compilación**, exige reconstruir el frontend.
3. Usar el perfil de producción, no el local:

   ```bash
   docker compose -f docker-compose.yml -f infrastructure/compose.production.yml up -d --build
   ```

4. Verificar sobre el dominio real (incluido desde fuera del servidor):
   - `/robots.txt` permite rastreo y referencia `/sitemap.xml`; sitemap contiene 63 URLs del origen correcto.
   - Portada y herramientas devuelven 200, canónicas e idiomas correctos; `?lang=en` contiene inglés sin JavaScript.
   - `/herramientas/spf` redirige a `/herramientas/spf/`; una ruta inexistente devuelve 404, no 200.
   - Informes/API/PDF siguen enviando `X-Robots-Tag: noindex`; portada pública no lo envía.
   - `/social/aramo.png` se ve; revisar enlace compartido y prueba de resultados enriquecidos.
   - No aparecen errores JS, enlaces rotos, textos provisionales o formulario que aparente enviar correos sin proveedor.
5. El propietario verifica el dominio en Google Search Console (DNS) y Bing Webmaster Tools y envía el sitemap. No se han creado cuentas ni enviado URLs automáticamente. Revisar URLs canónicas e idiomas con inspección de URL tras publicar.

## Captación sin anuncios

No se puede garantizar posicionamiento. La parte técnica permite rastrear y entender la web; hace falta contenido útil y confianza:

- Lanzar el repositorio público real con README, demo, límites y ejemplos anonimizados; enlazar la web cuando exista. No enlazar un repositorio inventado.
- Publicar demostraciones útiles en LinkedIn y comunidades pertinentes, sin spam: cómo interpretar SPF, encontrar el selector DKIM, pasar DMARC a una política protectora y verificar renovaciones TLS.
- Crear guías basadas en casos reales autorizados, con evidencias anonimizadas y enlace al comprobador correspondiente. Priorizar preguntas concretas; no hay volúmenes de búsquedas medidos ni promesas de tráfico.
- Colaborar con agencias/administradores que realmente usen la herramienta; enlaces editoriales legítimos, nunca compra masiva de backlinks, reseñas falsas o páginas geográficas clonadas.
- Medir en Search Console impresiones, clics, consultas y errores; separar esto de solicitudes y trabajos cobrados. No se ha añadido rastreo externo ni banners de cookies innecesarios.
- Revisar rendimiento móvil en el host definitivo antes de tocar más infraestructura. Actualizar contenido al cambiar los estándares, no añadir palabras clave repetidas.

## Pruebas y mantenimiento

```bash
cd frontend
npm run build
npm run test:seo
npm test
```

La prueba SEO genera versiones pública/privada en un directorio temporal, comprueba 221 archivos, 63 canónicas, exclusión de informes, alternates y metadatos. No convierte el build local en indexable. La CI incluye la prueba. El servidor de desarrollo Vite no reproduce el enrutado multidioma ni las respuestas HTTP de Nginx: validar también el despliegue.

Referencias oficiales: [guía SEO](https://developers.google.com/search/docs/fundamentals/seo-starter-guide), [idiomas](https://developers.google.com/search/docs/specialty/international/localized-versions), [JavaScript](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics), [sitemaps](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap).

Validación local adicional: ambas configuraciones Nginx superaron comprobación de sintaxis y 16 comprobaciones HTTP combinadas (idiomas, 404, assets y exclusión de informes) con un binario Debian 1.26 extraído temporalmente, sin instalar servicios ni tocar el host. Esto no sustituye validar la imagen de producción 1.28 y HTTPS en el destino.
