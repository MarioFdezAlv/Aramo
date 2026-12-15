import { useEffect, useState } from 'react'
import { api } from './api'

export type PublicSite = {
  origin: string; owner: string; email: string; repository: string
  offers: { title: string; price: string; scope: string }[]
  pages: Record<string, string[]>
}

export function usePublicSite() {
  const [site, setSite] = useState<PublicSite | null>(null)
  const [loaded, setLoaded] = useState(false)
  useEffect(() => {
    const controller = new AbortController()
    api<{ site: PublicSite | null }>('/api/site/', undefined, controller.signal)
      .then(result => setSite(result.site)).catch(() => { /* Public build fails closed below. */ })
      .finally(() => { if (!controller.signal.aborted) setLoaded(true) })
    return () => controller.abort()
  }, [])
  return { site, loaded }
}
