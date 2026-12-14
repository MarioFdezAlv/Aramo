import { t } from './i18n'
const descriptions = [
  "Cómo encuentran tu web y tu correo en Internet. Una configuración incorrecta puede hacer que no estén disponibles.",
  "Quién puede enviar correo en nombre de tu dominio. Estas medidas ayudan a dificultar la suplantación; no garantizan que todos los mensajes lleguen.",
  "Cómo se protege la conexión con tu web. El certificado ayuda al navegador a comprobar el dominio y a cifrar la comunicación; no garantiza que la web sea fiable.",
  "Qué instrucciones da tu web al navegador para proteger a sus visitantes. Una recomendación aquí no significa que hayan atacado tu web."
]
export function plainCategory(category: string, language: string) {
  return { lang: language, text: t(descriptions[['dns', 'email', 'tls', 'http'].indexOf(category)] || '') }
}
