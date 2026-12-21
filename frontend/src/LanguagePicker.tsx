import { useEffect, useId, useRef, useState } from 'react'
import { Check, ChevronDown, Globe2, Search } from 'lucide-react'
import { languages, t } from './i18n'

const aliases: Record<string, string> = {
  es: 'español spanish castellano', ca: 'catalan valenciano catalan', gl: 'gallego galician',
  eu: 'euskera vasco basque', oc: 'aranes occitano occitan', ast: 'asturiano asturian',
  en: 'ingles english', fr: 'frances french', de: 'aleman german', pt: 'portugues portuguese',
  it: 'italiano italian', nl: 'neerlandes holandes dutch', pl: 'polaco polish',
  ar: 'arabe arabic', zh: 'chino chinese mandarin', ja: 'japones japanese', ko: 'coreano korean',
}
const normalize = (value: string) => value.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().trim()

export function LanguagePicker({ locale, onChange }: { locale: string; onChange: (code: string) => Promise<void> }) {
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const [active, setActive] = useState(0)
  const root = useRef<HTMLDivElement>(null), trigger = useRef<HTMLButtonElement>(null), input = useRef<HTMLInputElement>(null)
  const id = useId()
  const matches = languages.filter(l => normalize(`${l.label} ${l.code} ${aliases[l.code]}`).includes(normalize(query)))
  const selected = languages.find(l => l.code === locale)!
  function close(restoreFocus = false) { setOpen(false); if (restoreFocus) trigger.current?.focus() }
  function show() { setQuery(''); setActive(Math.max(0, languages.findIndex(l => l.code === locale))); setOpen(true) }
  async function choose(code: string) { close(true); await onChange(code) }
  useEffect(() => {
    if (!open) return
    input.current?.focus()
    const outside = (event: PointerEvent) => { if (!root.current?.contains(event.target as Node)) setOpen(false) }
    document.addEventListener('pointerdown', outside)
    return () => document.removeEventListener('pointerdown', outside)
  }, [open])
  useEffect(() => {
    if (open) document.getElementById(`${id}-${matches[active]?.code}`)?.scrollIntoView({ block: 'nearest' })
  }, [active, open, query, id])
  return <div className="language-search" ref={root} onBlur={event => {
    if (!event.currentTarget.contains(event.relatedTarget as Node)) close()
  }} onKeyDown={event => { if (event.key === 'Escape' && open) { event.preventDefault(); event.stopPropagation(); close(true) } }}>
    <button ref={trigger} className="language-trigger" type="button" aria-label={t('Idioma')}
      aria-expanded={open} aria-haspopup="listbox" aria-controls={open ? `${id}-panel` : undefined} onClick={() => open ? close() : show()}>
      <Globe2 size={16} aria-hidden/><span lang={selected.code}>{selected.label}</span><ChevronDown size={14} aria-hidden/>
    </button>
    {open && <div className="language-popover" id={`${id}-panel`}>
      <div className="language-search-field"><Search size={16} aria-hidden/>
        <input ref={input} name="language-search" role="combobox" aria-label={t('Buscar idioma')} placeholder={t('Buscar idioma')}
          aria-expanded="true" aria-autocomplete="list" aria-controls={`${id}-list`}
          aria-activedescendant={matches[active] ? `${id}-${matches[active].code}` : undefined}
          value={query} autoComplete="off" spellCheck={false} onChange={event => { setQuery(event.target.value); setActive(0) }}
          onKeyDown={event => {
            if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
              event.preventDefault()
              if (matches.length) setActive(index => (index + (event.key === 'ArrowDown' ? 1 : -1) + matches.length) % matches.length)
            }
            if (event.key === 'Enter') { event.preventDefault(); if (matches[active]) void choose(matches[active].code) }
          }}/>
      </div>
      <ul className="language-options" id={`${id}-list`} role="listbox" aria-label={t('Idioma')}>
        {matches.map((language, index) => <li id={`${id}-${language.code}`} key={language.code} role="option"
          aria-selected={locale === language.code} className={active === index ? 'active' : ''}
          onPointerMove={() => setActive(index)} onMouseDown={event => event.preventDefault()}
          onClick={() => void choose(language.code)}>
          <span lang={language.code}>{language.label}</span><small>{language.code.toUpperCase()}</small>
          {locale === language.code && <Check size={15} aria-hidden/>}
        </li>)}
      </ul>
      {!matches.length && <p className="language-empty" role="status">{t('No se encontraron idiomas.')}</p>}
    </div>}
  </div>
}
