import type { ReactNode } from 'react'
import type { State } from './api'
import { Icon, type IconName } from './Icon'
import { LOOK, statusOf, type SlotStatus } from './status'

interface Props { state: State; locked: boolean; running: string | null; onDay: () => void; onCases: () => void; onRace: () => void; onReset: () => void }

function Action({ icon, children, ...rest }: { icon: IconName; children: ReactNode; disabled: boolean; onClick: () => void }) {
  return <button type="button" {...rest} className="flex min-h-11 items-center gap-2 rounded-md px-3 font-medium text-white transition-colors enabled:hover:bg-night-raised"><Icon name={icon} className="size-[1.15rem] text-mint" />{children}</button>
}

const ORDER: SlotStatus[] = ['confirmed', 'offered', 'person', 'danger', 'open', 'free']

export function Header({ state, locked, running, onDay, onCases, onRace, onReset }: Props) {
  const slots = state.technicians.flatMap((t) => state.slots.map((slot) => statusOf(state.bookings.find((b) => b.technician_id === t.id && b.slot === slot), state)))
  const count = (status: SlotStatus) => slots.filter((s) => s === status).length
  const date = new Date(`${state.date}T00:00`).toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long' })
  const { impact } = state
  const facts: [number, string, string][] = [
    [impact.refilled_slots, 'freed slots refilled', 'text-white'],
    [impact.other_human_cases, 'sent to a person', impact.other_human_cases ? 'text-amber' : 'text-white'],
    [impact.urgent_cases, 'danger caught', impact.urgent_cases ? 'text-coral' : 'text-white'],
    [impact.double_bookings, 'double bookings', 'text-white'],
  ]
  return (
    <header className="on-night bg-night text-white">
      <div className="mx-auto max-w-[100rem] px-4 pb-7 pt-3 sm:px-6">
        <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2">
          <p className="flex items-center gap-2.5 text-xl font-semibold"><span className="grid size-8 place-items-center rounded-md bg-mint text-night"><Icon name="check" className="size-5" /></span>VisitSure</p>
          <nav aria-label="Simulation controls" className="-mx-3 flex flex-wrap items-center gap-1 sm:mx-0">
            <Action icon="list" disabled={locked} onClick={onCases}>Test cases</Action>
            <Action icon="shield" disabled={locked} onClick={onRace}>Try to double-book</Action>
            <Action icon="reset" disabled={locked} onClick={onReset}>Reset</Action>
            <button type="button" disabled={locked} onClick={onDay} className="flex min-h-11 max-sm:mx-3 sm:ml-2 items-center gap-2 rounded-md bg-mint px-4 font-semibold text-night transition-colors enabled:hover:bg-white"><Icon name="play" className="size-4" />{running === 'Full day' ? 'Day is running' : 'Run the full day'}</button>
          </nav>
        </div>

        <div className="mt-7 grid items-end gap-x-12 gap-y-6 lg:grid-cols-[minmax(0,1fr)_auto]">
          <div>
            <h1 className="text-[clamp(1.9rem,4.2vw,3.4rem)] font-semibold leading-[1.05] tracking-tight">
              <span className="tabular-nums text-mint">{impact.confirmed_visits}</span> of {slots.length} slots confirmed
            </h1>
            <p className="mt-1.5 text-lg text-night-soft">Technicians on {date}</p>
          </div>
          <dl className="grid grid-cols-2 gap-x-8 gap-y-3 sm:flex">
            {facts.map(([value, label, tone]) => (
              <div key={label} className="flex max-w-32 flex-col-reverse justify-end"><dt className="text-sm leading-tight text-night-soft">{label}</dt><dd className={`text-3xl font-semibold leading-none tabular-nums ${tone}`}>{value}</dd></div>
            ))}
          </dl>
        </div>

        <div className="mt-6 flex gap-1" role="img" aria-label={ORDER.filter(count).map((s) => `${count(s)} ${LOOK[s].label.toLowerCase()}`).join(', ')}>
          {[...slots].sort((a, b) => ORDER.indexOf(a) - ORDER.indexOf(b)).map((status, i) => <span key={i} className={`h-2.5 flex-1 rounded-sm transition-colors duration-500 ${LOOK[status].bar}`} />)}
        </div>
        <ul className="mt-2.5 flex flex-wrap gap-x-5 gap-y-1 text-sm text-night-soft">
          {ORDER.filter(count).map((s) => <li key={s} className="flex items-center gap-1.5"><span className={`size-2.5 rounded-sm ${LOOK[s].bar}`} />{count(s)} {LOOK[s].label.toLowerCase()}</li>)}
          <li className="sm:ml-auto">Simulation with made-up customers</li>
        </ul>
      </div>
    </header>
  )
}
