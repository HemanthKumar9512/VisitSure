import { SLOT_LABEL, type Booking, type State } from './api'
import { Icon } from './Icon'
import { LOOK, statusOf } from './status'

export function Board({ state, onCallVisit, onSelect }: { state: State; onCallVisit: number | null; onSelect: (booking: Booking) => void }) {
  return (
    <section aria-label="Technician schedule" className="rounded-xl bg-panel p-4 sm:p-6">
      <div className="grid grid-cols-2 gap-2 lg:grid-cols-[7rem_repeat(4,minmax(0,1fr))] xl:grid-cols-[11rem_repeat(4,minmax(0,1fr))] xl:gap-3">
        <h2 className="col-span-2 text-xl font-semibold lg:col-span-1">Technicians</h2>
        {state.slots.map((slot) => <p key={slot} className="hidden self-end font-semibold text-soft lg:block">{SLOT_LABEL[slot]}</p>)}
        {state.technicians.map((technician) => {
          const mine = state.bookings.filter((b) => b.technician_id === technician.id)
          const sure = mine.filter((b) => statusOf(b, state) === 'confirmed').length
          return (
            <div key={technician.id} className="contents">
              <div className="col-span-2 mt-3 flex items-center gap-3 lg:col-span-1 lg:mt-0">
                <span aria-hidden="true" className="grid size-11 shrink-0 place-items-center rounded-full bg-night font-semibold text-mint lg:hidden xl:grid">{technician.name.split(' ').map((w) => w[0]).join('')}</span>
                <div><h3 className="text-lg font-semibold leading-tight">{technician.name}</h3><p className="text-sm text-soft">{sure} of {mine.length} confirmed</p></div>
              </div>
              {state.slots.map((slot) => {
                const booking = mine.find((b) => b.slot === slot)
                const time = <span className="mb-1 block text-xs font-semibold opacity-80 lg:hidden">{SLOT_LABEL[slot]}</span>
                if (!booking) return <div key={slot} className="min-h-28 rounded-lg border border-dashed border-soft/50 p-3 text-soft">{time}Free</div>
                const look = LOOK[statusOf(booking, state)]
                const live = booking.visit_id === onCallVisit
                return (
                  <button key={slot} type="button" onClick={() => onSelect(booking)} style={{ viewTransitionName: `visit-${booking.visit_id}` }}
                    aria-label={`${booking.customer}, ${SLOT_LABEL[slot]} with ${technician.name}: ${live ? 'on call now, ' : ''}${look.label}. Show why.`}
                    className={`group flex min-h-28 flex-col rounded-lg border p-3 text-left transition duration-200 hover:-translate-y-0.5 hover:shadow-[0_6px_16px_rgb(13_33_28/.18)] ${look.card} ${live ? 'animate-ring outline-3 outline-accent' : ''}`}>
                    {time}
                    <span className="text-lg font-semibold leading-tight">{booking.customer}</span>
                    <span className="text-sm">{booking.appliance}</span>
                    <span className="mt-auto flex items-center gap-1.5 pt-2 text-sm font-semibold">
                      {live ? <><Icon name="phone" className="size-4" />On call now</> : <>{look.icon && <Icon name={look.icon} className="size-4" />}{look.label}</>}
                    </span>
                  </button>
                )
              })}
            </div>
          )
        })}
      </div>
    </section>
  )
}
