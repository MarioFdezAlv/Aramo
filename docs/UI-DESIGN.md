# Interfaz orientada a tareas — 2026-11-25

La revisión anterior conservaba una estructura promocional genérica. Esta revisión cambia
la arquitectura de la pantalla, no solo los colores. No existe una regla objetiva que permita
atribuir una interfaz a IA; se evalúan utilidad, legibilidad y repetición innecesaria.

## Referencias consultadas

- https://www.gov.uk/guidance/government-design-principles — partir de necesidades y simplificar.
- https://design-system.service.gov.uk/components/details/ — ayuda secundaria desplegable.
- https://design-system.service.gov.uk/components/text-input/ — entrada etiquetada explícitamente.
- https://developer.mozilla.org/en-US/observatory/docs/faq — herramienta de auditoría y resultados agrupados.

No se copian marcas, activos ni código de estas referencias.

## Decisiones

- Una tarea principal: analizar un dominio. Encabezado descriptivo de tamaño contenido.
- Campo y botón separados, sin iconos ornamentales. Rojo reservado para marca y acción.
- Herramientas en filas con propósito concreto, no seis tarjetas intercambiables.
- Eliminadas las secciones promocionales de beneficios y pasos ya evidentes en el formulario.
- Alcance y solicitud de asistencia desplegables; funciones conservadas, sin competir con el análisis.
- Informe con título literal y colores de estado independientes de la identidad roja.
- CSS retirado de componentes eliminados, incluidas sus variantes responsive.

## Verificación

Build TypeScript/Vite/prerender correcto. Suite existente: 10/10, con adaptación del título
y apertura del formulario opcional. Inicio, DKIM e informe expandido: 1440/390 px en claro/oscuro,
12 combinaciones HTTP 200, sin overflow ni pageerror. Formulario desplegado también sin overflow.
Capturas `output/playwright/task-ui-*.png`; inspección visual de inicio escritorio claro y móvil oscuro.
API simulada en la comprobación de informes. No se alteró el backend.
