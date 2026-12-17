> Estado histórico: para la fase actual sin precios ni correo, consulta [INTEREST-PHASE.md](INTEREST-PHASE.md). GitHub y Docker ya están disponibles; los bloqueos antiguos de estos documentos no describen el estado actual.

# Flujo de cambios acordado

El mantenedor solicita que, tras cada cambio funcional terminado, se ejecuten las
pruebas pertinentes, se guarde un commit, se sincronice con el repositorio oficial
y se reconstruyan/recreen los servicios afectados del entorno local de pruebas.
No se trata de publicar cada archivo mientras está a medio editar.

Antes de la primera publicación, revisar archivos e historial para evitar secretos,
datos personales o artefactos locales. No incluir cambios ajenos ni usar force-push.
La autorización de sincronización no autoriza borrar datos, volúmenes o historial,
ni publicar una nueva instalación en Internet. Pedir confirmación para operaciones
con pérdida de datos o cambios destructivos.

## Bloqueos comprobados el 2026-12-14

- La integración GitHub del agente no tiene una identidad autenticada disponible.
  El operador debe conectar la cuenta desde Settings → Profile → GitHub accounts.
- El proceso local carece de acceso al socket Docker y sudo requiere contraseña.
  La concesión de permisos debe efectuarla el operador; no cambiar permisos desde el agente.
- Tras cambiar pertenencia a grupos, los procesos existentes no adquieren automáticamente
  los grupos nuevos. Verificar de nuevo las capacidades efectivas antes de desplegar.

No se ha instalado un watcher ni una automatización desatendida. Estos pasos forman
parte de la entrega de cambios solicitados y quedan condicionados a los accesos efectivos.

## Actualización 2026-12-17

- GitHub y Docker están operativos y verificados con publicaciones reales.
- Si `git push` falla con «could not read Username», usar el credential helper de
  `gh` solo para ese comando, sin cambiar la configuración global:
  `git -c credential.helper='!gh auth git-credential' push origin HEAD`.
- El motor Rust se compila y prueba en Docker (`rust:1.93-slim`); fmt/clippy usan
  la imagen completa `rust:1.93` con los componentes añadidos. No afectan a los
  servicios locales desplegados, que no incluyen el motor.
