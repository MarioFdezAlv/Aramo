# Traducciones de informes

## Fuente y alcance

El motor conserva los resultados originales. `reports/localization.py` transforma
solo la presentación. La API recibe `?lang=…`; conserva los enum internos para que
los filtros del frontend no dependan del idioma. El PDF traduce también sus etiquetas.
Los idiomas completos de esta revisión son es, ca, gl, eu, ast, oc, en, fr y pt.
El resto utiliza castellano en los resultados web y **inglés en la descarga PDF**,
con aviso explícito en la interfaz. Sin parámetro de idioma, el PDF conserva castellano
por defecto; un idioma explícito no soportado utiliza inglés. Se normalizan variantes
regionales, como `pt-PT` y `oc-ES-aranes`. La respuesta declara `Content-Language`.

`reports/translations/source.json` registra los literales del escáner. Los JSON por
idioma son los catálogos editables, no traducciones en tiempo real. Algunos literales
son documentación interna en inglés; se conservan, no se muestran como resultados.
Las plantillas dinámicas se reconocen de forma completa y preservan los valores.
No aplicar reemplazos globales a evidencia remota, registros DNS ni URLs.

## Mantener y comprobar

1. Al cambiar una frase del motor, actualizar el manifiesto y los ocho catálogos.
2. Si cambia una plantilla dinámica, actualizar TEMPLATES y sus pruebas, manteniendo
   los grupos de valores sin traducir. Añadir también cualquier frase corta nueva.
3. Mantener alineadas las claves de API relevantes en frontend/src/locales. La paridad
   de claves NO certifica calidad lingüística ni traducción de los ocho idiomas fuera
   de este alcance. No confundir palabras idénticas entre idiomas con un fallback.
4. Ejecutar `.venv/bin/pytest -q` y en frontend `npm run build` y `npm test`.
5. Generar PDF por idioma con datos simulados, incluidas evidencias largas, y comprobar
   texto extraíble, acentos, márgenes y paginación. Inspeccionar visualmente los PDF.
6. Revisar con hablantes nativos antes de afirmar validación lingüística profesional,
   especialmente aranés y asturiano. La revisión técnica no reemplaza esa validación.

## Fuentes

Inter se deriva de la fuente WOFF2 ya distribuida en frontend, con licencia OFL incluida.
Al generar las instancias estáticas regular/negrita, asignar nombres PostScript únicos
(AramoInter-Regular / AramoInter-Bold); ReportLab puede deduplicar incorrectamente
las fuentes si ambas conservan el mismo nombre interno. Peachy Rebels replica la marca.

Las tarifas propuestas de los JSON de reports/locales son borradores. PUBLIC_SITE sigue
siendo la fuente de contenido comercial/legal explícitamente aprobado en producción;
no sustituir sus datos por valores provisionales ni inventar traducciones contractuales.

## Portada e índice (2026-12-07)

La portada blanca incluye marca, dominio, fecha, puntuación/cobertura y alcance.
Un valor no evaluado se representa con raya, no cero. Los nueve catálogos incluyen
los nuevos textos de portada, índice y secciones.

`ReportDocument` utiliza `BaseDocTemplate.multiBuild` y `TableOfContents` de ReportLab.
`afterFlowable` registra categorías, hallazgos y tarifas con su página definitiva y
marcadores únicos. No calcular páginas de forma aproximada ni fijarlas manualmente.
El índice puede ocupar varias páginas; sus enlaces y el panel de marcadores del PDF
apuntan a las secciones reales. Se cuenta la portada como página 1.

Pruebas: 178 backend aprobadas, tres PostgreSQL omitidas sin base de prueba.
Nueve PDF normales y cuatro de estrés (hasta 24 páginas, evidencia de 12.000 caracteres
y dominio largo) verificados mediante extracción de texto, márgenes y destinos de
enlaces. Los PDF de prueba están en output/pdf-review, no contienen datos de clientes.
La calidad lingüística no se presenta como certificada por hablantes nativos.

## Revisión 2026-12-12 — servicios orientados a necesidades

Los 17 catálogos incluyen los 26 mensajes nuevos de portada, servicios, resumen y
formulario, y las cuatro explicaciones sencillas por categoría. Se eliminó el
fallback inglés de estas secciones y se corrigieron los textos heredados del
formulario que aún aparecían en castellano en ocho idiomas. La portada estática y
los metadatos reutilizan el mismo catálogo. Árabe usa RTL, con dominio y correo LTR.

La comprobación de catálogos incluye `service-copy.json`. Las pruebas de navegador
recorren los 17 idiomas en móvil y escritorio, verificando el contenido de servicios,
formulario y resumen, ausencia de errores JS y desbordamiento horizontal.

Esto no cambia el alcance previo de las traducciones del motor ni del PDF (nueve
idiomas técnicos y fallback PDF inglés). No equivale a revisión lingüística nativa.
