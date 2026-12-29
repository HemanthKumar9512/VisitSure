import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { bookings, dayName, SLOT_LABEL, type Availability, type Fields, type TeamBookings, type Visit } from './api'
import { MoveDialog } from './CustomerPage'
import { Dialog } from './Dialogs'
import { Field, Message, PRIMARY, SECONDARY, Select, SlotPicker, type When } from './Form'
import { Icon, type IconName } from './Icon'

const ACTIVE = ['requested', 'booked', 'offered', 'confirmed', 'unconfirmed']
const LOOK: Record<string, { label: string; card: string; icon: IconName }> = {
  requested: { label: 'To review', card: 'border-amber bg-warn-soft text-warn', icon: 'clock' },
  booked: { label: 'Approved', card: 'border-accent bg-accent-soft text-accent', icon: 'check' },
  offered: { label: 'Offered', card: 'border-accent bg-accent-soft text-accent', icon: 'clock' },
  confirmed: { label: 'Confirmed', card: 'border-accent bg-accent text-white', icon: 'check' },
  unconfirmed: { label: 'Not reached', card: 'border-amber bg-warn-soft text-warn', icon: 'phone' },
}

export function TeamBookingsPage({ onCalls }: { onCalls: () => void }) {
  const [data, setData] = useState<TeamBookings | null>(null)
  const [availability, setAvailability] = useState<Availability | null>(null)
  const [day, setDay] = useState('')
  const [open, setOpen] = useState<number | null>(null)
  const [adding, setAdding] = useState(false)
  const [moving, setMoving] = useState<Visit | null>(null)
  const [message, setMessage] = useState<{ text: string; bad?: boolean }>({ text: '' })
  const [busy, setBusy] = useState(false)

  const refresh = useCallback(async () => {
    const [team, free] = await Promise.all([bookings.team(), bookings.availability()])
    setData(team); setAvailability(free)
    setDay((old) => (free.days.some((d) => d.date === old) ? old : team.tomorrow))
  }, [])

  useEffect(() => {
    const load = () => { refresh().catch((e) => setMessage({ text: e.message, bad: true })) }
    load()
    const source = new EventSource('/api/events') // new requests appear at once
    source.onmessage = (event) => { if (JSON.parse(event.data).workspace === 'live') load() }
    return () => source.close()
  }, [refresh])

  async function act(work: () => Promise<unknown>, done: string) {
    setBusy(true); setMessage({ text: '' })
    try { await work(); setMessage({ text: done }); setOpen(null); return true } catch (error) { setMessage({ text: (error as Error).message, bad: true }); return false } finally { setBusy(false); refresh().catch(() => undefined) }
  }

  if (!data || !availability) return <main className="p-6"><Message {...message} />{!message.text && <p role="status" className="text-soft">Loading bookings…</p>}</main>

  const active = data.bookings.filter((b) => ACTIVE.includes(b.status))
  const requests = active.filter((b) => b.status === 'requested').sort((a, b) => Number(!!b.danger) - Number(!!a.danger) || a.created_at.localeCompare(b.created_at))
  const toCall = active.filter((b) => b.date === data.tomorrow && b.status === 'booked').length
  const selected = active.find((b) => b.id === open)
  const review = (visit: Visit, action: 'approve' | 'reject', note = '') => act(() => bookings.review(visit.id, action, note), `${visit.customer}’s visit was ${action === 'approve' ? 'approved' : 'declined'}. They can see this now.`)

  return (
    <>
      <header className="on-night bg-night text-white"><div className="mx-auto flex max-w-[100rem] flex-wrap items-end justify-between gap-5 px-4 pb-7 pt-3 sm:px-6">
        <div>
          <h1 className="text-[clamp(1.9rem,4.2vw,3.4rem)] font-semibold leading-[1.05] tracking-tight"><span className="tabular-nums text-mint">{requests.length}</span> {requests.length === 1 ? 'request' : 'requests'} to review</h1>
          <p className="mt-1.5 text-lg text-night-soft">{active.length - requests.length} approved or confirmed in the coming days</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {toCall > 0 && <button type="button" onClick={onCalls} className="flex min-h-12 items-center gap-2 rounded-lg border border-night-line px-4 font-semibold transition-colors hover:border-mint hover:text-mint"><Icon name="phone" />Call {toCall} for tomorrow</button>}
          <button type="button" onClick={() => setAdding(true)} className="flex min-h-12 items-center gap-2 rounded-lg bg-mint px-4 font-semibold text-night transition-colors hover:bg-white"><Icon name="plus" />Add a booking</button>
        </div>
      </div></header>

      <main className="mx-auto grid max-w-[100rem] items-start gap-4 p-3 sm:p-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.9fr)]">
        <div className="lg:col-span-2 empty:hidden">{message.text && <Message {...message} />}</div>
        <section aria-label="Requests to review" className="rounded-xl bg-panel p-4 sm:p-6">
          <h2 className="text-xl font-semibold">Requests to review</h2>
          {!requests.length && <p className="mt-1 text-soft">All reviewed. New requests from customers appear here at once.</p>}
          <ul className="mt-3 grid gap-3">
            {requests.map((v) => (
              <li key={v.id} className={`animate-arrive rounded-lg p-3.5 ${v.danger ? 'bg-danger-soft' : 'bg-page'}`}>
                <Details visit={v} />
                <div className="mt-3 flex flex-wrap gap-2 text-sm">
                  <button type="button" disabled={busy} onClick={() => review(v, 'approve')} className="min-h-10 rounded-md bg-accent px-3.5 font-semibold text-white transition-colors enabled:hover:bg-night">Approve</button>
                  <button type="button" disabled={busy} onClick={() => setOpen(v.id)} className={SECONDARY}>Move or decline</button>
                </div>
              </li>
            ))}
          </ul>
        </section>

        <section aria-label="Schedule" className="min-w-0 rounded-xl bg-panel p-4 sm:p-6">
          <h2 className="text-xl font-semibold">Schedule for {dayName(day, true)}</h2>
          <div role="group" aria-label="Day" className="mt-3 flex gap-1.5 overflow-x-auto pb-1">
            {availability.days.map((d) => {
              const count = active.filter((b) => b.date === d.date).length
              return <button key={d.date} type="button" aria-pressed={d.date === day} onClick={() => setDay(d.date)} className={`min-h-14 min-w-24 shrink-0 flex-1 rounded-lg border px-2 leading-tight transition-colors ${d.date === day ? 'border-accent bg-accent text-white' : 'border-line hover:border-accent'}`}><span className="block font-semibold">{dayName(d.date)}</span><span className="block text-sm">{count} of 12</span></button>
            })}
          </div>
          <div className="mt-5 grid grid-cols-2 gap-2 xl:grid-cols-[9rem_repeat(4,minmax(0,1fr))]">
            <span className="hidden xl:block" />{availability.slots.map((s) => <p key={s} className="hidden font-semibold text-soft xl:block">{SLOT_LABEL[s]}</p>)}
            {data.technicians.map((t) => (
              <div key={t.id} className="contents">
                <h3 className="col-span-2 mt-3 text-lg font-semibold leading-tight xl:col-span-1 xl:mt-0 xl:self-center">{t.name}</h3>
                {availability.slots.map((slot) => {
                  const visit = active.find((b) => b.date === day && b.slot === slot && b.technician_id === t.id)
                  const time = <span className="mb-1 block text-xs font-semibold xl:hidden">{SLOT_LABEL[slot]}</span>
                  if (!visit) return <div key={slot} className="min-h-24 rounded-lg border border-dashed border-soft/50 p-3 text-soft">{time}Free</div>
                  const look = visit.danger ? { ...LOOK[visit.status], card: 'border-danger bg-danger text-white' } : LOOK[visit.status]
                  return (
                    <button key={slot} type="button" onClick={() => setOpen(visit.id)} className={`flex min-h-24 flex-col rounded-lg border p-3 text-left transition duration-200 hover:-translate-y-0.5 hover:shadow-[0_6px_16px_rgb(13_33_28/.18)] ${look.card}`}>
                      {time}<span className="break-words text-lg font-semibold leading-tight">{visit.customer}</span><span className="text-sm">{visit.appliance}</span>
                      <span className="mt-auto flex items-center gap-1.5 pt-2 text-sm font-semibold"><Icon name={look.icon} className="size-4" />{look.label}</span>
                    </button>
                  )
                })}
              </div>
            ))}
          </div>
        </section>
      </main>

      {selected && !moving && <VisitDialog visit={selected} busy={busy} onClose={() => setOpen(null)} onMove={() => setMoving(selected)} onReview={(action, note) => review(selected, action, note)} />}
      {moving && <TeamMove visit={moving} availability={availability} technicians={data.technicians} active={active} onClose={() => setMoving(null)}
        onMove={(to) => { const visit = moving; setMoving(null); act(() => bookings.teamMove(visit.id, to), `${visit.customer}’s visit was moved and approved.`) }} />}
      {adding && <AddDialog availability={availability} onClose={() => setAdding(false)} onSave={async (fields) => { await bookings.add(fields); setAdding(false); setMessage({ text: 'Booking added and approved.' }); await refresh() }} />}
    </>
  )
}

function Details({ visit }: { visit: Visit }) {
  return (
    <>
      <p className="text-lg font-semibold leading-tight">{visit.customer}</p>
      <p className="font-medium">{dayName(visit.date)}, {SLOT_LABEL[visit.slot]}, with {visit.technician}</p>
      <p className="mt-1 text-soft">{visit.appliance}: {visit.problem}</p>
      <p className="text-sm text-soft">{visit.landmark}, phone {visit.phone}, {visit.language === 'hi' ? 'Hindi' : 'English'}</p>
      {visit.danger && <p className="mt-1 flex items-center gap-1.5 font-semibold text-danger"><Icon name="alert" className="size-4" />Possible danger ({visit.danger}). Contact them first.</p>}
    </>
  )
}

function VisitDialog({ visit, busy, onClose, onMove, onReview }: { visit: Visit; busy: boolean; onClose: () => void; onMove: () => void; onReview: (action: 'approve' | 'reject', note: string) => void }) {
  const [note, setNote] = useState(visit.review_note ?? '')
  return (
    <Dialog title={LOOK[visit.status].label} onClose={onClose}>
      <div className="mt-3 rounded-lg bg-page p-4"><Details visit={visit} /></div>
      <div className="mt-4"><Field label="Message to the customer (optional)" value={note} maxLength={200} onChange={(e) => setNote(e.target.value)} /></div>
      <div className="mt-5 flex flex-wrap gap-2">
        {visit.status === 'requested' && <button type="button" disabled={busy} onClick={() => onReview('approve', note)} className={PRIMARY}>Approve</button>}
        <button type="button" disabled={busy} onClick={onMove} className={`${SECONDARY} min-h-12`}>Move</button>
        <button type="button" disabled={busy} onClick={() => onReview('reject', note)} className={`${SECONDARY} min-h-12 text-danger`}>{visit.status === 'requested' ? 'Decline' : 'Cancel visit'}</button>
      </div>
    </Dialog>
  )
}

function TeamMove({ visit, availability, technicians, active, onMove, onClose }: { visit: Visit; availability: Availability; technicians: TeamBookings['technicians']; active: Visit[]; onMove: (fields: Fields) => void; onClose: () => void }) {
  const [technician, setTechnician] = useState('')
  const pick = (to: When) => onMove({ ...to, technician_id: technician ? Number(technician) : null })
  return (
    <MoveDialog visit={visit} availability={availability} note="Moving it also approves it." onMove={pick} onClose={onClose}>
      <div className="mt-4"><Select label="Technician" value={technician} onChange={(e) => setTechnician(e.target.value)}><option value="">Any free technician</option>{technicians.map((t) => <option key={t.id} value={t.id}>{t.name} ({active.filter((b) => b.technician_id === t.id).length} visits this week)</option>)}</Select></div>
    </MoveDialog>
  )
}

function AddDialog({ availability, onSave, onClose }: { availability: Availability; onSave: (fields: Fields) => Promise<void>; onClose: () => void }) {
  const [when, setWhen] = useState<When>({ date: availability.days[0].date, slot: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!when.slot) return setError('Choose a time first.')
    setBusy(true); setError('')
    try { await onSave({ ...Object.fromEntries(new FormData(event.currentTarget)), ...when } as Fields) } catch (e) { setError((e as Error).message); setBusy(false) }
  }
  return (
    <Dialog title="Add a booking" onClose={onClose}>
      <p className="mt-1 text-soft">For customers who phone in. It is approved at once.</p>
      <form onSubmit={submit} className="mt-4 grid gap-4">
        <SlotPicker availability={availability} value={when} onChange={setWhen} />
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Customer name" name="name" required minLength={2} maxLength={80} />
          <Field label="Phone number" name="phone" type="tel" required maxLength={20} />
          <Select label="Appliance" name="appliance" required defaultValue=""><option value="" disabled>Choose an appliance</option>{availability.appliances.map((a) => <option key={a}>{a}</option>)}</Select>
          <Select label="Language for calls" name="language"><option value="en">English</option><option value="hi">हिंदी</option></Select>
          <Field label="Problem" name="problem" required minLength={3} maxLength={300} />
          <Field label="Landmark" name="landmark" required minLength={3} maxLength={120} />
        </div>
        <Message text={error} bad />
        <button type="submit" disabled={busy} className={PRIMARY}>{busy ? 'Saving…' : 'Add booking'}</button>
      </form>
    </Dialog>
  )
}
