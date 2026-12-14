import { useSyncExternalStore } from 'react'
import es from './locales/es.json'

export const languages = [
  { code: 'es', label: 'Castellano' }, { code: 'ca', label: 'Català / Valencià' },
  { code: 'gl', label: 'Galego' }, { code: 'eu', label: 'Euskara' },
  { code: 'oc', label: 'Aranés' }, { code: 'ast', label: 'Asturianu' },
  { code: 'en', label: 'English' }, { code: 'fr', label: 'Français' },
  { code: 'de', label: 'Deutsch' }, { code: 'pt', label: 'Português' },
  { code: 'it', label: 'Italiano' }, { code: 'nl', label: 'Nederlands' },
  { code: 'pl', label: 'Polski' }, { code: 'ar', label: 'العربية' },
  { code: 'zh', label: '简体中文' }, { code: 'ja', label: '日本語' },
  { code: 'ko', label: '한국어' },
]
type Catalog = Record<string, string>
const modules = import.meta.glob(['./locales/*.json', '!./locales/es.json'], { import: 'default' }) as Record<string, () => Promise<Catalog>>
const cache: Record<string, Catalog> = { es }
const listeners = new Set<() => void>()
let locale = 'es'
let generation = 0
function valid(code: string | null) { return languages.some(l => l.code === code) ? code! : null }
export function currentLocale() { return locale }
export function t(source: string): string { return cache[locale]?.[source] ?? source }
export async function setLocale(requested: string) {
  const next = valid(requested)
  if (!next) return
  const ticket = ++generation
  try {
    if (!cache[next]) cache[next] = await modules[`./locales/${next}.json`]()
  } catch { return } // Keep the current, fully loaded language if a chunk cannot load.
  if (ticket !== generation) return
  locale = next
  document.documentElement.lang = next === 'oc' ? 'oc-ES-aranes' : next === 'zh' ? 'zh-Hans' : next
  document.documentElement.dir = next === 'ar' ? 'rtl' : 'ltr'
  try { localStorage.setItem('aramo-language', next) } catch { /* Optional storage. */ }
  // Keep reports and query parameters intact, including when storage is disabled.
  const url = new URL(window.location.href)
  if (next === 'es') url.searchParams.delete('lang')
  else url.searchParams.set('lang', next)
  window.history.replaceState(null, '', url)
  listeners.forEach(fn => fn())
}
export async function initializeLocale() {
  let stored: string | null = null
  try { stored = localStorage.getItem('aramo-language') } catch { /* Optional storage. */ }
  const query = valid(new URLSearchParams(window.location.search).get('lang'))
  // Spanish remains the default; browser preferences never override an explicit choice.
  await setLocale(query ?? valid(stored) ?? 'es')
}
function subscribe(fn: () => void) { listeners.add(fn); return () => { listeners.delete(fn) } }
export function useLocale() {
  const value = useSyncExternalStore(subscribe, () => locale, () => 'es')
  return [value, setLocale] as const
}

export function localizedHref(path: string) {
  const url = new URL(path, window.location.origin)
  if (locale === 'es') url.searchParams.delete('lang')
  else url.searchParams.set('lang', locale)
  return url.pathname + url.search + url.hash
}
