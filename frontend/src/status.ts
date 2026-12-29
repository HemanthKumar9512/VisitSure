import type { Booking, State } from './api'
import type { IconName } from './Icon'

export type SlotStatus = 'danger' | 'person' | 'confirmed' | 'offered' | 'open' | 'free'

/** One place decides how a slot is shown, so the board and the progress bar always agree. */
export function statusOf(booking: Booking | undefined, state: State): SlotStatus {
  if (!booking) return 'free'
  const cases = state.cases.filter((c) => c.visit_id === booking.visit_id && c.kind !== 'QUESTION')
  if (cases.some((c) => c.kind === 'DANGER')) return 'danger'
  if (cases.length) return 'person'
  if (booking.status === 'confirmed') return 'confirmed'
  return state.to_call.some((c) => c.visit_id === booking.visit_id && c.waiting_id) ? 'offered' : 'open'
}

/** "1 needs a person", but "2 need a person". */
export const phrase = (n: number, status: SlotStatus) => `${n} ${status === 'person' && n > 1 ? 'need a person' : LOOK[status].label.toLowerCase()}`

export const LOOK: Record<SlotStatus, { label: string; icon: IconName | null; card: string; bar: string }> = {
  danger: { label: 'Danger reported', icon: 'alert', card: 'bg-danger text-white border-danger', bar: 'bg-coral' },
  person: { label: 'Needs a person', icon: 'person', card: 'bg-warn-soft text-warn border-amber', bar: 'bg-amber' },
  confirmed: { label: 'Confirmed', icon: 'check', card: 'bg-accent text-white border-accent', bar: 'bg-mint' },
  offered: { label: 'Held for waiting list', icon: 'clock', card: 'bg-accent-soft text-accent border-accent', bar: 'bg-mint/45' },
  open: { label: 'To be confirmed', icon: null, card: 'bg-panel text-ink border-line', bar: 'bg-white/25' },
  free: { label: 'Free', icon: null, card: '', bar: 'bg-white/10' },
}
