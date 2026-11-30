# Diseño público e idiomas — 2026-11-26

## Objetivo

Aramo es una herramienta gratuita y abierta para comprobar dominios y descargar informes.
El modelo de Mario es cobrar por corregir problemas, no cobrar por la auditoría ni vender
una suscripción SaaS. También sirve de escaparate profesional. No se han inventado
precios, clientes, testimonios, certificaciones ni enlaces a un repositorio remoto.
La contratación y las tarifas siguen pendientes de definición. En modo local el formulario
registra interés, no envía correos ni acepta pagos. El nuevo modo público configura tarifas
y contacto directo: véase [preparación del lanzamiento](LAUNCH.md).

## Referencias consultadas

- https://www.hardenize.com/ — acceso directo a una comprobación de dominio y explicación
  del producto antes del formulario. Se toma el patrón de tarea principal visible,
  no sus claims comerciales ni su monitorización.
- https://proton.me/business — jerarquía editorial, separación de beneficios y acciones,
  explicación de confianza y apertura. No se trasladan sus certificaciones a Aramo.
- https://www.cloudflare.com/application-services/ — agrupar por problema/área, evitando
  presentar una lista de siglas sin contexto.

Se conserva la identidad burdeos y el logotipo tipográfico. La portada incorpora un
formulario con jerarquía, tres pasos, herramientas individuales y un bloque de apertura.
Se reducen sombras decorativas; los estados conservan etiquetas, no solo colores.
El favicon es un SVG propio. No hay fuentes, imágenes o traducciones externas en ejecución.

## Idiomas

17 opciones: es, ca (catalán/valenciano), gl, eu, oc (aranés), ast, en, fr, de, pt, it,
nl, pl, ar, zh (simplificado), ja y ko. Aranés usa `lang="oc-ES-aranes"`; chino,
`lang="zh-Hans"`. Árabe cambia la dirección del documento a RTL. Dominios y evidencias
mantienen dirección LTR cuando procede.

- 155 entradas de interfaz por idioma, incluidas páginas informativas, formularios,
  navegación, categorías y estados. Catálogos en `frontend/src/locales/*.json`.
- El castellano es el idioma predeterminado. `?lang=` tiene prioridad sobre la preferencia
  guardada. La elección explícita nunca se sustituye por la del navegador.
- Se conserva el idioma en enlaces internos y en la URL del informe, incluso sin storage.
- Cambio de idioma sin recargar formularios ni perder dominio, selector o resultados.
- Carga separada de los catálogos: solo se descarga el idioma solicitado.
- Las traducciones son borradores elaborados con IA, sin revisión de hablantes nativos.
  Especialmente aranés, asturiano y euskera requieren revisión lingüística antes de difusión.
  Las traducciones legales no convierten los borradores existentes en documentos legales finales.

### Límite explícito

El contenido técnico dinámico generado por el backend y el PDF permanece en castellano.
La interfaz muestra una nota al consultar informes en otro idioma; no se presenta como
una traducción integral de los informes. Las evidencias no se envían a traductores ni se
alteran. Algunos errores específicos del backend también pueden conservar el original.
La siguiente fase para informes multilingües exige claves estables para mensajes del motor,
catálogos técnicos revisados y fuentes PDF compatibles con CJK y escritura árabe.

## Validación

`npm run check:locales` verifica correspondencia entre selector y archivos, paridad de
claves, valores no vacíos y cobertura de las llamadas estáticas a `t()`. Forma parte del build.
Las pruebas existentes verifican navegación, tema, polling, evidencia escapada, filtro,
PDF, errores del servidor e interés con código de eliminación en escritorio y móvil.
Las comprobaciones adicionales de navegador se guardan en `output/playwright/`.

Resultado verificado: build correcto y 10/10 pruebas funcionales. Matriz de navegador:
272 combinaciones (17 idiomas × 4 rutas × 2 temas × 2 tamaños), HTTP 200, sin overflow
horizontal ni errores JavaScript. Verificados además cambio de idioma sin perder el
dominio escrito, navegación y recarga persistentes, storage bloqueado y ancho de 320 px.
Los informes de la matriz utilizan respuestas API simuladas; no equivalen a un escaneo
real ni a una verificación del contenedor Docker actualizado.

## Aplicación local

La revisión no publica nada, no cambia puertos y mantiene `noindex`.
Docker requiere contraseña del propietario en este host. Con los servicios existentes
sanos, reconstruir únicamente el frontend:

```bash
cd /home/mario/Aramo
sudo docker compose up -d --build --no-deps frontend
```

No se cambia el backend, la base de datos ni los volúmenes. Verificar después
http://localhost:8090 y la dirección LAN configurada.

## Revisión visual — 2026-11-30

Petición: más presencia y menos austeridad, sin cambiar el funcionamiento del análisis.
Referencias consultadas: [Internet.nl](https://internet.nl/) (herramientas por ámbito),
[MDN Observatory](https://developer.mozilla.org/en-US/observatory) (enfoque en análisis
y explicación) y [Security Headers](https://securityheaders.com/) (acción directa).
No se reproducen sus estadísticas, puntuaciones ni marcas.

- Nueva portada burdeos, tipografía sans de mayor escala y panel de análisis protagonista.
- Diagrama SVG decorativo DNS/dominio/TLS, sin resultados ni estados ficticios.
- Catálogo de seis herramientas en cuadrícula, proceso en tres pasos e informes
  con mejor separación de resumen, categorías y evidencia.
- Conservados marca, traducciones, controles, RTL, contraste por tema y foco de teclado.
  Sin dependencias ni fuentes remotas. `presentation.css` concentra la nueva capa visual.
- Build y 10 pruebas existentes pasan. Navegador: 32 combinaciones de cuatro rutas,
  dos temas, español/árabe y 1440/390 px; HTTP 200, sin overflow ni errores JavaScript.
  Capturas inspeccionadas en `output/playwright/polish-*.png`; informes simulados.
- Docker no accesible y `sudo -n` exige contraseña: aplicación al contenedor pendiente,
  usando el comando de la sección anterior. No se han cambiado puertos ni backend.

### Ajustes posteriores solicitados el mismo día

- Selector sustituido por desplegable con búsqueda: nombres nativos, códigos y alias
  en español/inglés, sin distinguir tildes. Flechas/Enter, Escape, restauración del
  foco y cierre exterior. Dos mensajes nuevos traducidos en los 17 catálogos.
- Tema oscuro único desde el HTML inicial, sin interruptor ni lectura del tema antiguo.
- Marca 48 px en escritorio / 40 px en móvil con Space Grotesk 700, subconjunto local
  de 2,2 KB para «Aramo», distribuido con SIL OFL en `public/fonts/`. Fuente de origen:
  Google Fonts / Space Grotesk; sin solicitudes a terceros durante la navegación.
- «fecho n’Asturies» bajo la marca, con símbolo asturiano decorativo, siguiendo la
  colocación existente en Concertia. Se mantiene en asturiano en todos los idiomas.
- Verificado buscador, alias, teclado, estado vacío, cierre exterior, persistencia y
  conservación del dominio escrito. Ocho combinaciones es/ar a 320/390/768/1440 px:
  sin overflow ni errores JS. Build y 10 pruebas existentes pasan.

### Tipografía igual a Concertia

Por petición posterior del titular, se sustituye Space Grotesk por las fuentes de
`Concertia/apps/web/src/styles/fonts.ts`: Peachy Rebels para marca y sello, e Inter
para interfaz y encabezados (fallback del sistema para escrituras no cubiertas).
Peachy Rebels se copia del activo local de Concertia; Inter variable se aloja localmente
con su licencia. No hay peticiones de fuentes a terceros en tiempo de ejecución.
Se elimina la cruz y el sello sobresale físicamente a la derecha: 24 px en escritorio,
16 px en móvil, incluso con interfaz RTL. Fuentes cargadas y geometría comprobadas en
navegador; build y ocho combinaciones de tamaños/es-ar correctos.

### DKIM sin saltos ni hueco reservado

El editor DKIM se despliega como panel flotante anclado al botón, en lugar de ocupar
espacio vacío cuando está cerrado. Cierre con Escape, clic exterior o salida del foco;
el selector escrito se conserva. No es modal ni bloquea el resto del formulario.
Verificadas medidas idénticas del hero, texto izquierdo y formulario antes/después en
34 combinaciones (17 idiomas × 390/1440 px), más teclado y cierre exterior. Build y
10 pruebas existentes correctos. Captura: `output/playwright/dkim-popover-mobile.png`.
