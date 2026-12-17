export type Finding = { id: string; name: string; category: string; status: string; severity: string;
  evidence: string; explanation: string; consequences: string; recommendation: string; docs: string[]; weight: number }
export type Audit = { language?: string; id: string; domain: string; tool: string; state: string; progress: number; findings: Finding[];
  score: { value: number | null; coverage: number; assessed: number; total: number }; cached: boolean; error: string }

export async function api<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const headers: Record<string, string> = {}
  if (body !== undefined) {
    const tokenResponse = await fetch('/api/csrf/', { signal, credentials: 'same-origin' })
    if (!tokenResponse.ok) throw new Error('No se pudo conectar al servidor. Inténtalo más tarde.')
    const token = await tokenResponse.json()
    headers['X-CSRFToken'] = token.csrfToken
    headers['Content-Type'] = 'application/json'
  }
  const response = await fetch(path, { method: body === undefined ? 'GET' : 'POST', headers,
    body: body === undefined ? undefined : JSON.stringify(body), credentials: 'same-origin', signal })
  if (response.status === 204) return undefined as T
  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    const message = data.detail || data.domain?.[0] || data.selector?.[0] || data.email?.[0] || data.description?.[0] || data.service?.[0] || data.token?.[0] || data.consent?.[0]
    throw new Error(typeof message === 'string' ? message : response.status === 404
      ? 'No se encuentra el informe. Puede haber caducado.' : 'No se pudo completar la solicitud.')
  }
  return data as T
}
