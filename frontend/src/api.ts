export type Workspace = 'live' | 'demo'
export interface User { email: string; name: string; role: 'customer' | 'team' }
export interface Visit { id: number; date: string; slot: string; appliance: string; problem: string | null; landmark: string | null; status: string; review_note: string | null; technician: string | null; technician_id: number | null; customer: string; phone: string; language: string; danger: string | null; created_at: string }
export interface Availability { days: { date: string; free: Record<string, number> }[]; slots: string[]; appliances: string[] }
export interface TeamBookings { bookings: Visit[]; technicians: { id: number; name: string }[]; tomorrow: string }
export type Fields = Record<string, string | number | null>
export type Status = 'held' | 'confirmed'
export interface Booking { technician: string; technician_id: number; slot: string; customer: string; appliance: string; status: Status; visit_id: number }
export interface ToCall { visit_id: number; customer_id: number; name: string; language: string; do_not_call: boolean; appliance: string; slot: string; waiting_id: number | null }
export interface Waiting { id: number; name: string; appliance: string; priority: number; preferred_slots: string[]; status: string }
export interface Turn { speaker: 'agent' | 'customer'; kind: string; text: string }
export interface Case { id: string; call_id: string; customer_name: string; visit_id: number; kind: string; reason: string; priority: number; may_call: boolean; customer_said: { type: string; value: string } | null }
export interface CallSummary { call_id: string; customer_name: string; visit_id: number; waiting_id: number | null }
export interface Decision { action: string; code: string; reason: string; agent: string; customer_name?: string; slot?: string | null; customer_said?: { type: string; value: string } | null; extraction?: Record<string, unknown> | null; source_ids?: string[]; created_at: string }
export interface CallDetail extends CallSummary { created_at: string; turns: Turn[]; decisions: Decision[]; waiting_for: string | null }
export interface Impact { confirmed_visits: number; refilled_slots: number; urgent_cases: number; other_human_cases: number; double_bookings: number }
export interface State { date: string; slots: string[]; technicians: { id: number; name: string }[]; bookings: Booking[]; to_call: ToCall[]; waiting: Waiting[]; cases: Case[]; calls: CallSummary[]; decisions: Decision[]; impact: Impact; running: boolean }
export interface Race { results: { visit_id: number; accepted: boolean; message: string; ms: number }[]; rows_in_database: number; index: string }
export interface LiveEvent { type: 'node' | 'turn' | 'call_started' | 'reset' | 'run_started' | 'run_finished' | 'booking'; workspace: Workspace; stopped?: boolean; call_id?: string; node?: string; name?: string; error?: string; calls?: number; checks?: Record<string, boolean> }

export class ApiError extends Error {
  constructor(message: string, readonly status: number) { super(message) }
}

/** The server explains bad input as a list of problems, one for each field. */
function explain(detail: unknown, status: number): string {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg).replace(/^Value error, /, '')
  return `The server returned an error (${status}).`
}

async function request<T>(path: string, body?: unknown): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api${path}`, body === undefined ? undefined : {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    })
  } catch {
    throw new ApiError('Cannot reach the server. Check that the backend is running.', 0)
  }
  if (!response.ok) {
    const problem = await response.json().catch(() => null)
    if (response.status === 401 && !path.startsWith('/auth/')) window.dispatchEvent(new Event('signed-out'))
    throw new ApiError(explain(problem?.detail, response.status), response.status)
  }
  return response.json()
}

export const auth = {
  me: () => request<User | null>('/auth/me'),
  login: (fields: Fields) => request<User>('/auth/login', fields),
  signup: (fields: Fields) => request<User>('/auth/signup', fields),
  logout: () => request('/auth/logout', {}),
}

export const bookings = {
  availability: () => request<Availability>('/availability'),
  mine: () => request<Visit[]>('/my/bookings'),
  book: (fields: Fields) => request('/my/bookings', fields),
  cancel: (id: number) => request(`/my/bookings/${id}/cancel`, {}),
  move: (id: number, fields: Fields) => request(`/my/bookings/${id}/move`, fields),
  team: () => request<TeamBookings>('/team/bookings'),
  add: (fields: Fields) => request('/team/bookings', fields),
  review: (id: number, action: 'approve' | 'reject', note: string) => request(`/team/bookings/${id}/${action}`, { note }),
  teamMove: (id: number, fields: Fields) => request(`/team/bookings/${id}/move`, fields),
}

/** The control room works on real customers or on the simulation. */
export const controlRoom = (workspace: Workspace) => {
  const q = `?workspace=${workspace}`
  return {
    state: () => request<State>(`/state${q}`),
    call: (id: string) => request<CallDetail>(`/calls/${id}${q}`),
    why: (visitId: number) => request<Decision[]>(`/visits/${visitId}/why${q}`),
    startCall: (c: ToCall) => request<{ call_id: string }>(`/calls${q}`, { customer_id: c.customer_id, visit_id: c.visit_id, waiting_id: c.waiting_id }),
    turn: (id: string, type: string, value = '') => request(`/calls/${id}/turns${q}`, { type, value }),
    resolve: (id: string, action: string) => request(`/cases/${id}/resolve${q}`, { action }),
    scenarios: () => request<{ number: number; title: string }[]>('/scenarios'),
    heard: (id: string, lines: number) => request(`/calls/${id}/heard`, { lines }),
    stop: () => request('/run/stop', {}),
    reset: () => request('/reset', {}),
    runDay: () => request('/run/day', {}),
    runCase: (n: number) => request(`/run/case/${n}`, {}),
    doubleBook: () => request<Race>('/double-book', {}),
  }
}

export const SLOT_LABEL: Record<string, string> = { '09-11': '9 – 11 am', '11-13': '11 am – 1 pm', '14-16': '2 – 4 pm', '16-18': '4 – 6 pm' }

/** "2026-12-30" as "Wed, 30 Dec", without any time zone shift. */
export const dayName = (date: string, long = false) => new Date(`${date}T00:00`).toLocaleDateString('en-IN', { weekday: long ? 'long' : 'short', day: 'numeric', month: long ? 'long' : 'short' })
