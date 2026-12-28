import { useCallback, useEffect, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { api, type CallDetail, type Decision, type LiveEvent, type Race, type State } from './api'
import { Board } from './Board'
import { CallPanel } from './CallPanel'
import { RaceDialog, WhyDialog } from './Dialogs'
import { FlowGraph } from './FlowGraph'
import { CustomerList, HumanQueue, WaitingList } from './Lists'
import { speak, stopSpeaking } from './voice'

type Notice = { text: string; bad?: boolean }

export default function App() {
  const [state, setState] = useState<State | null>(null)
  const [call, setCall] = useState<CallDetail | null>(null)
  const [scenarios, setScenarios] = useState<{ number: number; title: string }[]>([])
  const [node, setNode] = useState<string | null>(null)
  const [running, setRunning] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState<Notice | null>(null)
  const [why, setWhy] = useState<{ title: string; decisions: Decision[] } | null>(null)
  const [race, setRace] = useState<Race | null>(null)
  const [speaking, setSpeaking] = useState(false)
  const nodeQueue = useRef<string[]>([])
  const callId = useRef<string | null>(null)
  const shownPlaces = useRef('')

  const fail = useCallback((error: unknown) => setNotice({ text: error instanceof Error ? error.message : 'Something went wrong.', bad: true }), [])

  const refresh = useCallback(async () => {
    try {
      const next = await api.state()
      const places = JSON.stringify(next.bookings.map((b) => [b.visit_id, b.technician_id, b.slot]))
      const moved = shownPlaces.current !== '' && shownPlaces.current !== places
      shownPlaces.current = places
      if (moved && document.startViewTransition && !document.hidden) {
        // The browser animates each booking from its old place to the new one.
        const transition = document.startViewTransition(() => flushSync(() => setState(next)))
        transition.ready.catch(() => undefined) // a newer change may skip this animation
      } else setState(next)
      if (callId.current) {
        const detail = await api.call(callId.current)
        if (detail.call_id === callId.current) setCall(detail)
      }
    } catch (error) { fail(error) }
  }, [fail])

  const openCall = useCallback((id: string | null) => {
    callId.current = id
    if (id) api.call(id).then(setCall, fail)
    else setCall(null)
  }, [fail])

  useEffect(() => {
    let source: EventSource
    let timer = 0
    let retry = 0
    const connect = () => {
      source = new EventSource('/api/events')
      source.onopen = () => { setNotice((n) => (n?.bad ? null : n)); refresh(); api.scenarios().then(setScenarios, fail) }
      source.onmessage = receive
      source.onerror = () => {
        setNotice({ text: 'Live updates are disconnected. Trying again…', bad: true })
        // The browser retries dropped connections itself, but gives up after an error response.
        if (source.readyState === EventSource.CLOSED) retry = window.setTimeout(connect, 2000)
      }
    }
    const receive = (message: MessageEvent) => {
      const event: LiveEvent = JSON.parse(message.data)
      if (event.type === 'node') { nodeQueue.current.push(event.node!); return }
      if (event.type === 'run_started') { setRunning(event.name!); setNotice(null) }
      if (event.type === 'reset') openCall(null)
      if (event.type === 'call_started') openCall(event.call_id!)
      if (event.type === 'run_finished') {
        setRunning(null)
        const failed = Object.entries(event.checks ?? {}).filter(([, ok]) => !ok).map(([name]) => name)
        setNotice(event.error ? { text: `${event.name} stopped: ${event.error}`, bad: true }
          : failed.length ? { text: `${event.name} failed: ${failed.join('; ')}`, bad: true }
          : { text: event.checks ? `${event.name} passed all ${Object.keys(event.checks).length} checks.` : `${event.name} finished: ${event.calls} calls made.` })
      }
      window.clearTimeout(timer)
      timer = window.setTimeout(refresh, 60) // several events often arrive together
    }
    connect()
    // Steps finish in milliseconds, so they are shown one by one at a speed people can follow.
    const ticker = window.setInterval(() => { const next = nodeQueue.current.shift(); if (next && next !== '__interrupt__') setNode(next) }, 220)
    return () => { source.close(); window.clearTimeout(retry); window.clearInterval(ticker); window.clearTimeout(timer) }
  }, [refresh, openCall, fail])

  const lastReply = call?.turns.at(-1)
  useEffect(() => { if (speaking && lastReply?.speaker === 'agent') speak(lastReply.text); else stopSpeaking() }, [speaking, lastReply?.text, lastReply?.speaker, call?.turns.length])

  async function act(work: () => Promise<unknown>) {
    setBusy(true); setNotice(null)
    try { await work(); await refresh() } catch (error) { fail(error) } finally { setBusy(false) }
  }

  if (!state) {
    return (
      <main className="mx-auto max-w-xl p-8">
        <h1 className="text-2xl font-semibold">VisitSure</h1>
        {notice ? <><p role="alert" className="mt-3 text-danger">{notice.text}</p><button type="button" onClick={refresh} className="mt-3 min-h-10 rounded bg-accent px-4 font-semibold text-white">Try again</button></>
          : <p role="status" className="mt-3 text-soft">Loading tomorrow’s schedule…</p>}
      </main>
    )
  }

  const locked = busy || running !== null || state.running
  const { impact } = state
  const figures: [string, number, string][] = [
    ['Confirmed visits', impact.confirmed_visits, 'of 12 slots'], ['Freed slots refilled', impact.refilled_slots, 'from the waiting list'],
    ['Danger cases caught', impact.urgent_cases, 'sent to a person first'], ['Other cases for a person', impact.other_human_cases, 'not guessed'],
    ['Double bookings', impact.double_bookings, 'blocked by the database'],
  ]

  return (
    <div className="mx-auto max-w-[96rem] p-3 sm:p-6">
      <header className="flex flex-wrap items-end justify-between gap-4 pb-5">
        <div>
          <p className="font-semibold text-accent">VisitSure</p>
          <h1 className="text-3xl font-semibold leading-tight tracking-tight">{new Date(`${state.date}T00:00`).toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long' })}</h1>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button type="button" disabled={locked} onClick={() => act(api.runDay)} className="min-h-11 rounded bg-accent px-4 font-semibold text-white">Run the full day</button>
          <select aria-label="Run a test case" value="" disabled={locked} onChange={(e) => act(() => api.runCase(Number(e.target.value)))} className="min-h-11 max-w-60 rounded border border-line bg-panel px-3 font-medium">
            <option value="" disabled>Run a test case</option>
            {scenarios.map((s) => <option key={s.number} value={s.number}>{s.number}. {s.title}</option>)}
          </select>
          <button type="button" disabled={locked} onClick={() => act(async () => setRace(await api.doubleBook()))} className="min-h-11 rounded border border-line bg-panel px-4 font-medium">Try to double-book</button>
          <button type="button" disabled={locked} onClick={() => act(api.reset)} className="min-h-11 rounded border border-line bg-panel px-4 font-medium">Reset data</button>
        </div>
      </header>

      <div role={notice?.bad ? 'alert' : 'status'} className="empty:hidden">
        {(notice || running) && <p className={`mb-4 rounded-md px-4 py-3 font-medium ${notice?.bad ? 'bg-danger-soft text-danger' : 'bg-accent-soft text-accent'}`}>{notice?.text ?? `${running} is running. Calls appear as they happen.`}</p>}
      </div>

      <main className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_22rem] xl:grid-cols-[minmax(0,1fr)_27rem]">
        {/* On a phone the order is board, call and cases, then the rest. */}
        <div className="contents lg:grid lg:min-w-0 lg:gap-4">
          <Board state={state} onSelect={(b) => api.why(b.visit_id).then((decisions) => setWhy({ title: `Why: ${b.customer}`, decisions }), fail)} />
          <div className="order-3 grid min-w-0 gap-4">
          <FlowGraph active={node} />
          <section aria-label="Results of this simulation" className="rounded-lg bg-panel p-4 sm:p-6">
            <h2 className="text-lg font-semibold">Results so far <span className="font-normal text-soft">(simulation)</span></h2>
            <dl className="mt-3 grid grid-cols-2 gap-x-6 gap-y-4 md:grid-cols-5">
              {figures.map(([label, value, note]) => <div key={label} className="flex flex-col-reverse justify-end"><dt className="text-sm leading-snug"><span className="font-medium">{label}</span><span className="block text-soft">{note}</span></dt><dd className="text-3xl font-semibold tabular-nums">{value}</dd></div>)}
            </dl>
          </section>
          <WaitingList state={state} />
          </div>
        </div>
        <div className="order-2 grid min-w-0 gap-4">
          {call ? <CallPanel key={call.call_id} call={call} busy={locked} simulated={running !== null} speaking={speaking} onSpeaking={setSpeaking} onClose={() => openCall(null)}
              onTurn={(type, value) => act(() => api.turn(call.call_id, type, value))} onWhy={(d) => setWhy({ title: `Why: ${call.customer_name}`, decisions: [d] })} />
            : <CustomerList state={state} busy={locked} onOpen={(c) => openCall(c.call_id)} onCall={(c) => act(async () => openCall((await api.startCall(c)).call_id))} />}
          <HumanQueue cases={state.cases} busy={locked} onResolve={(c, action) => act(() => api.resolve(c.id, action))} />
        </div>
      </main>
      {why && <WhyDialog {...why} onClose={() => setWhy(null)} />}
      {race && <RaceDialog race={race} onClose={() => setRace(null)} />}
    </div>
  )
}
