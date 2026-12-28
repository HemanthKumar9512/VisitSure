import { SLOT_LABEL, type Booking, type State } from './api'

type Look = { box: string; label: string }

function lookOf(booking: Booking, state: State): Look {
  const cases = state.cases.filter((c) => c.visit_id === booking.visit_id && c.kind !== 'QUESTION')
  if (cases.some((c) => c.kind === 'DANGER')) return { box: 'bg-danger text-white border-danger', label: 'Danger reported' }
  if (cases.length) return { box: 'bg-warn-soft text-warn border-warn/40', label: 'Needs a person' }
  if (booking.status === 'confirmed') return { box: 'bg-accent text-white border-accent', label: 'Confirmed' }
  const offered = state.to_call.some((c) => c.visit_id === booking.visit_id && c.waiting_id)
  return offered ? { box: 'bg-accent-soft text-accent border-accent', label: 'Held for waiting list' }
    : { box: 'bg-panel text-ink border-line', label: 'Not confirmed yet' }
}

export function Board({ state, onSelect }: { state: State; onSelect: (booking: Booking) => void }) {
  return (
    <section aria-label="Technician schedule" className="rounded-lg bg-panel p-4 sm:p-6">
      <div className="grid grid-cols-2 gap-2 lg:grid-cols-[5.5rem_repeat(4,minmax(0,1fr))] xl:grid-cols-[8.5rem_repeat(4,minmax(0,1fr))] xl:gap-3">
        <div className="hidden lg:block" />
        {state.slots.map((slot) => <div key={slot} className="hidden text-sm font-semibold text-soft lg:block">{SLOT_LABEL[slot]}</div>)}
        {state.technicians.map((technician) => (
          <div key={technician.id} className="contents">
            <h3 className="col-span-2 mt-3 self-center text-lg font-semibold leading-tight first:mt-0 lg:col-span-1 lg:mt-0">{technician.name}</h3>
            {state.slots.map((slot) => {
              const booking = state.bookings.find((b) => b.technician_id === technician.id && b.slot === slot)
              const time = <span className="mb-1 block text-xs font-semibold opacity-80 lg:hidden">{SLOT_LABEL[slot]}</span>
              if (!booking) {
                return <div key={slot} className="min-h-24 rounded-md border border-dashed border-soft/50 p-3 text-soft">{time}Free</div>
              }
              const look = lookOf(booking, state)
              return (
                <button key={slot} type="button" onClick={() => onSelect(booking)} style={{ viewTransitionName: `visit-${booking.visit_id}` }}
                  aria-label={`${booking.customer}, ${SLOT_LABEL[slot]} with ${technician.name}: ${look.label}. Show why.`}
                  className={`flex min-h-24 flex-col rounded-md border p-3 text-left transition-colors hover:brightness-95 ${look.box}`}>
                  {time}
                  <span className="text-lg font-semibold leading-tight">{booking.customer}</span>
                  <span className="text-sm">{booking.appliance}</span>
                  <span className="mt-auto pt-2 text-sm font-medium">{look.label}</span>
                </button>
              )
            })}
          </div>
        ))}
      </div>
    </section>
  )
}
