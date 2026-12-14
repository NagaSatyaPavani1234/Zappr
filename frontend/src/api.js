// All calls to the backend go through here. The website and the backend share one address.
const KEY = 'zappr-token'

export const session = {
  get token() {
    return localStorage.getItem(KEY)
  },
  start: (token) => localStorage.setItem(KEY, token),
  end: () => localStorage.removeItem(KEY),
}

/** The Zappr admin has a separate login that ends when the tab is closed. */
export const adminSession = {
  get token() {
    return sessionStorage.getItem('zappr-admin-token')
  },
  start: (token) => sessionStorage.setItem('zappr-admin-token', token),
  end: () => sessionStorage.removeItem('zappr-admin-token'),
}

function readError(detail) {
  if (Array.isArray(detail)) {
    const first = detail[0]
    const field = String(first?.loc?.at(-1) ?? '').replaceAll('_', ' ')
    const text = String(first?.msg ?? 'Please check the form').replace('Value error, ', '')
    return first?.type === 'value_error' || !field ? text : `${field[0].toUpperCase()}${field.slice(1)}: ${text}`
  }
  return detail?.message ?? detail ?? 'Something went wrong. Please try again.'
}

export async function api(path, { method = 'GET', body } = {}) {
  const headers = {}
  const login = path.startsWith('/admin/') ? adminSession : session
  if (login.token) headers.Authorization = `Bearer ${login.token}`
  const isFile = body instanceof FormData
  if (body && !isFile) headers['Content-Type'] = 'application/json'

  let response
  try {
    response = await fetch(`/api${path}`, { method, headers, body: isFile ? body : body && JSON.stringify(body) })
  } catch {
    throw new Error('Cannot reach Zappr. Check that the Zappr window is still open.')
  }
  if (response.status === 204) return null
  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    if (response.status === 401 && login.token) {
      login.end()
      location.assign(login === adminSession ? '/admin' : '/login')
    }
    const error = new Error(readError(data.detail))
    error.status = response.status
    error.leadId = data.detail?.lead_id
    throw error
  }
  return data
}

export const rupees = (n) => (n == null ? '' : `₹${Number(n).toLocaleString('en-IN')}`)

export const shortDate = (value) =>
  new Date(value).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })

export const dateTime = (value) =>
  new Date(value).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })

export const today = () => new Date().toLocaleDateString('en-CA')

export const showPhone = (phone) => (phone?.length === 12 ? `+91 ${phone.slice(2, 7)} ${phone.slice(7)}` : phone && `+${phone}`)
