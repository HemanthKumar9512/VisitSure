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
export interface LiveEvent { type: 'node' | 'turn' | 'call_started' | 'reset' | 'run_started' | 'run_finished'; call_id?: string; node?: string; name?: string; error?: string; calls?: number; checks?: Record<string, boolean> }

async function request<T>(path: string, body?: unknown): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api${path}`, body === undefined ? undefined : {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    })
  } catch {
    throw new Error('Cannot reach the server. Check that the backend is running.')
  }
  if (!response.ok) {
    const problem = await response.json().catch(() => null)
    throw new Error(typeof problem?.detail === 'string' ? problem.detail : `The server returned an error (${response.status}).`)
  }
  return response.json()
}

export const api = {
  state: () => request<State>('/state'),
  call: (id: string) => request<CallDetail>(`/calls/${id}`),
  why: (visitId: number) => request<Decision[]>(`/visits/${visitId}/why`),
  scenarios: () => request<{ number: number; title: string }[]>('/scenarios'),
  startCall: (c: ToCall) => request<{ call_id: string }>('/calls', { customer_id: c.customer_id, visit_id: c.visit_id, waiting_id: c.waiting_id }),
  turn: (id: string, type: string, value = '') => request(`/calls/${id}/turns`, { type, value }),
  resolve: (id: string, action: string) => request(`/cases/${id}/resolve`, { action }),
  reset: () => request('/reset', {}),
  runDay: () => request('/run/day', {}),
  runCase: (n: number) => request(`/run/case/${n}`, {}),
  doubleBook: () => request<Race>('/double-book', {}),
}

export const SLOT_LABEL: Record<string, string> = { '09-11': '9 – 11 am', '11-13': '11 am – 1 pm', '14-16': '2 – 4 pm', '16-18': '4 – 6 pm' }
