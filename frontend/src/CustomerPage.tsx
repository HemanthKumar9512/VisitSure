import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { ApiError, bookings, dayName, SLOT_LABEL, type Availability, type Fields, type User, type Visit } from './api'
import { Dialog } from './Dialogs'
import { Field, Message, PRIMARY, SECONDARY, Select, SlotPicker, type When } from './Form'
import { Icon, type IconName } from './Icon'

const OPEN = ['requested', 'booked', 'confirmed', 'unconfirmed']
const STATUS: Record<string, { label: string; detail: string; icon: IconName; look: string }> = {
  requested: { label: 'Waiting for approval', detail: 'Our team is reviewing your request. Your slot is held.', icon: 'clock', look: 'bg-warn-soft text-warn' },
  booked: { label: 'Approved', detail: 'We will call you the day before to confirm.', icon: 'check', look: 'bg-accent-soft text-accent' },
  confirmed: { label: 'Confirmed', detail: 'The technician will come at this time.', icon: 'check', look: 'bg-accent text-white' },
  unconfirmed: { label: 'We could not reach you', detail: 'Our team will decide what to do with this visit.', icon: 'phone', look: 'bg-warn-soft text-warn' },
  cancelled: { label: 'Cancelled', detail: '', icon: 'close', look: 'bg-page text-soft' },
  rejected: { label: 'Not accepted', detail: '', icon: 'close', look: 'bg-danger-soft text-danger' },
}

function BookingCard({ visit, onMove, onCancel }: { visit: Visit; onMove: () => void; onCancel: () => void }) {
  const status = STATUS[visit.status] ?? STATUS.requested
  const open = OPEN.includes(visit.status)
  return (
    <li className={`rounded-xl bg-panel p-4 sm:p-5 ${open ? '' : 'opacity-80'}`}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-xl font-semibold leading-tight">{dayName(visit.date, true)}</p>
          <p className="text-lg">{SLOT_LABEL[visit.slot]}, {visit.appliance.toLowerCase()}</p>
        </div>
        <p className={`flex items-center gap-1.5 rounded-md px-2.5 py-1 font-semibold ${status.look}`}><Icon name={status.icon} className="size-4" />{status.label}</p>
      </div>
      <p className="mt-2 text-soft">{visit.problem}{visit.landmark && `, near ${visit.landmark.replace(/^near /i, '')}`}</p>
      {open && visit.status !== 'requested' && visit.technician && <p className="mt-1 font-medium">Technician: {visit.technician}</p>}
      {open && visit.danger && <p className="mt-2 flex items-start gap-2 rounded-lg bg-danger-soft px-3 py-2 font-medium text-danger"><Icon name="alert" className="mt-0.5 size-5" />Stop using the appliance now. If you see smoke or fire, or smell gas, move away and call emergency services.</p>}
      {status.detail && <p className="mt-1 text-soft">{status.detail}</p>}
      {visit.review_note && <p className="mt-2 rounded-lg bg-page px-3 py-2">Message from our team: {visit.review_note}</p>}
      {open && <div className="mt-3 flex gap-2"><button type="button" onClick={onMove} className={SECONDARY}>Change time</button><button type="button" onClick={onCancel} className={`${SECONDARY} text-danger`}>Cancel visit</button></div>}
    </li>
  )
}

export function CustomerPage({ user }: { user: User }) {
  const [visits, setVisits] = useState<Visit[] | null>(null)
  const [availability, setAvailability] = useState<Availability | null>(null)
  const [when, setWhen] = useState<When>({ date: '', slot: '' })
  const [moving, setMoving] = useState<Visit | null>(null)
  const [cancelling, setCancelling] = useState<Visit | null>(null)
  const [message, setMessage] = useState<{ text: string; bad?: boolean }>({ text: '' })
  const [busy, setBusy] = useState(false)
  const form = useRef<HTMLFormElement>(null)

  const refresh = useCallback(async () => {
    const [mine, free] = await Promise.all([bookings.mine(), bookings.availability()])
    setVisits(mine); setAvailability(free)
    setWhen((old) => (old.date ? old : { date: free.days.find((d) => Object.values(d.free).some(Boolean))?.date ?? '', slot: '' }))
  }, [])
  const fail = (error: unknown) => setMessage({ text: (error as Error).message, bad: true })

  useEffect(() => {
    refresh().catch(fail)
    // Approvals by the team appear without reloading the page.
    const id = window.setInterval(() => { if (!document.hidden) refresh().catch(() => undefined) }, 15000)
    return () => window.clearInterval(id)
  }, [refresh])

  async function act(work: () => Promise<unknown>, done: string) {
    setBusy(true); setMessage({ text: '' })
    try { await work(); setMessage({ text: done }); await refresh(); return true } catch (error) {
      fail(error)
      if (error instanceof ApiError && error.status === 409) { setWhen((old) => ({ ...old, slot: '' })); refresh().catch(() => undefined) }
      return false
    } finally { setBusy(false) }
  }

  async function book(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!when.slot) return setMessage({ text: 'Choose a time first.', bad: true })
    const fields = { ...Object.fromEntries(new FormData(event.currentTarget)), ...when } as Fields
    if (await act(() => bookings.book(fields), 'Request sent. We are holding this slot while our team reviews it.')) {
      form.current?.reset(); setWhen((old) => ({ ...old, slot: '' }))
    }
  }

  const upcoming = visits?.filter((v) => OPEN.includes(v.status)) ?? []
  const earlier = visits?.filter((v) => !OPEN.includes(v.status)) ?? []

  return (
    <>
      <header className="bg-night text-white"><div className="mx-auto max-w-[80rem] px-4 pb-8 pt-4 sm:px-6">
        <h1 className="text-[clamp(1.9rem,4.2vw,3.2rem)] font-semibold leading-[1.05] tracking-tight">Hello, {user.name}</h1>
        <p className="mt-1.5 text-lg text-night-soft">{visits === null ? 'Loading your visits…' : upcoming.length ? `Your next visit is on ${dayName(upcoming[0].date, true)}, ${SLOT_LABEL[upcoming[0].slot]}.` : 'You have no visits booked. Choose a time below.'}</p>
      </div></header>

      <main className="mx-auto grid max-w-[80rem] items-start gap-6 p-4 sm:p-6 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
        <section aria-label="Book a visit" className="rounded-xl bg-panel p-4 sm:p-6">
          <h2 className="text-2xl font-semibold">Book a repair visit</h2>
          {availability ? (
            <form ref={form} onSubmit={book} className="mt-4 grid gap-4">
              <SlotPicker availability={availability} value={when} onChange={setWhen} />
              <Select label="Appliance" name="appliance" required defaultValue=""><option value="" disabled>Choose an appliance</option>{availability.appliances.map((a) => <option key={a}>{a}</option>)}</Select>
              <Field label="What is the problem?" name="problem" required minLength={3} maxLength={300} hint="If there is smoke, sparks, a burning smell or gas, stop using the appliance now." />
              <Field label="Landmark near your address" name="landmark" required minLength={3} maxLength={120} />
              <Message {...message} />
              <button type="submit" disabled={busy} className={PRIMARY}>{busy ? 'Sending…' : when.slot ? `Request ${dayName(when.date)}, ${SLOT_LABEL[when.slot]}` : 'Request this visit'}</button>
            </form>
          ) : <Message {...message} />}
        </section>

        <section aria-label="Your visits">
          <h2 className="text-2xl font-semibold">Your visits</h2>
          {visits?.length === 0 && <p className="mt-2 text-soft">Your requests will appear here, with their status.</p>}
          <ul className="mt-3 grid gap-3">{upcoming.map((v) => <BookingCard key={v.id} visit={v} onMove={() => setMoving(v)} onCancel={() => setCancelling(v)} />)}</ul>
          {earlier.length > 0 && <details className="mt-4"><summary className="min-h-10 cursor-pointer font-medium">Closed visits ({earlier.length})</summary><ul className="mt-2 grid gap-3">{earlier.map((v) => <BookingCard key={v.id} visit={v} onMove={() => undefined} onCancel={() => undefined} />)}</ul></details>}
        </section>
      </main>

      {moving && availability && <MoveDialog visit={moving} availability={availability} note="A new time needs a new approval from our team." onClose={() => setMoving(null)}
        onMove={(to) => { const id = moving.id; setMoving(null); act(() => bookings.move(id, { ...to }), 'New time requested. Our team will review it.') }} />}
      {cancelling && (
        <Dialog title="Cancel this visit?" onClose={() => setCancelling(null)}>
          <p className="mt-2 text-lg">{dayName(cancelling.date, true)}, {SLOT_LABEL[cancelling.slot]}, {cancelling.appliance.toLowerCase()}. Your slot will be given to someone else.</p>
          <div className="mt-5 flex flex-wrap gap-2">
            <button type="button" onClick={() => { const id = cancelling.id; setCancelling(null); act(() => bookings.cancel(id), 'Your visit is cancelled.') }} className="min-h-12 rounded-lg bg-danger px-5 font-semibold text-white">Cancel visit</button>
            <button type="button" onClick={() => setCancelling(null)} className={`${SECONDARY} min-h-12`}>Keep visit</button>
          </div>
        </Dialog>
      )}
    </>
  )
}

export function MoveDialog({ visit, availability, note, onMove, onClose, children }: { visit: Visit; availability: Availability; note: string; onMove: (to: When) => void; onClose: () => void; children?: React.ReactNode }) {
  const [to, setTo] = useState<When>({ date: availability.days.some((d) => d.date === visit.date) ? visit.date : availability.days[0].date, slot: '' })
  return (
    <Dialog title="Change the time" onClose={onClose}>
      <p className="mb-4 mt-1 text-soft">Now {dayName(visit.date)}, {SLOT_LABEL[visit.slot]}. {note}</p>
      <SlotPicker availability={availability} value={to} onChange={setTo} />
      {children}
      <button type="button" disabled={!to.slot} onClick={() => onMove(to)} className={`${PRIMARY} mt-5`}>{to.slot ? `Move to ${dayName(to.date)}, ${SLOT_LABEL[to.slot]}` : 'Choose a time'}</button>
    </Dialog>
  )
}
