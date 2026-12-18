// Docker explicitly sets /api for the Nginx proxy. Local builds can run on any allowed frontend origin.
const API = (import.meta.env.VITE_API_URL?.trim() || 'http://127.0.0.1:8000').replace(/\/+$/, '')

export async function request(path, { body, token, signal, responseType = 'json' } = {}) {
  const isForm = body instanceof FormData
  let response
  try {
    response = await fetch(`${API}${path}`, {
      method: body === undefined ? 'GET' : 'POST',
      headers: {
        ...(isForm || body === undefined ? {} : { 'Content-Type': 'application/json' }),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: isForm ? body : JSON.stringify(body),
      signal,
    })
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new Error('Could not reach EvidenceLens. Check that the local FastAPI server is running.')
  }
  if (response.ok && responseType === 'blob') return response.blob()
  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    const detail = Array.isArray(data.detail)
      ? data.detail.map(({ loc, msg }) => `${loc.at(-1)}: ${msg}`).join(' · ')
      : data.detail
    throw Object.assign(new Error(detail || `Request failed (HTTP ${response.status}).`), { status: response.status })
  }
  return data
}

export function secureLink(value) {
  try {
    const url = new URL(value)
    return url.protocol === 'https:' || url.protocol === 'http:' ? url.href : null
  } catch {
    return null
  }
}
