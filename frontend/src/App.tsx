import { useCallback, useEffect, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { api, type CallDetail, type Decision, type LiveEvent, type Race, type State } from './api'
import { Board } from './Board'
import { CallPanel } from './CallPanel'
import { CasesDialog, RaceDialog, WhyDialog, type CaseResults } from './Dialogs'
import { FlowGraph } from './FlowGraph'
import { Header } from './Header'
import { Icon } from './Icon'
import { CustomerList, DecisionFeed, HumanQueue, WaitingList } from './Lists'
import { speak, stopSpeaking } from './voice'

type Notice = { text: string; bad?: boolean }

export default function App() {
  const [state, setState] = useState<State | null>(null)
  const [call, setCall] = useState<CallDetail | null>(null)
  const [scenarios, setScenarios] = useState<{ number: number; title: string }[]>([])
  const [node, setNode] = useState<string | null>(null)
  const [visited, setVisited] = useState<string[]>([])
  const [results, setResults] = useState<CaseResults>({})
  const [showCases, setShowCases] = useState(false)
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
      if (event.type === 'call_started') { nodeQueue.current = []; setVisited([]); openCall(event.call_id!) }
      if (event.type === 'run_finished') {
        setRunning(null)
        const number = Number(event.name?.match(/^Case (\d)$/)?.[1])
        if (number && event.checks) setResults((old) => ({ ...old, [number]: event.checks! }))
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
    const ticker = window.setInterval(() => { const next = nodeQueue.current.shift(); if (next && next !== '__interrupt__') { setNode(next); setVisited((old) => [...old, next]) } }, 220)
    return () => { source.close(); window.clearTimeout(retry); window.clearInterval(ticker); window.clearTimeout(timer) }
  }, [refresh, openCall, fail])

  const lastReply = call?.turns.at(-1)
  useEffect(() => { if (speaking && lastReply?.speaker === 'agent') speak(lastReply.text); else stopSpeaking() }, [speaking, lastReply?.text, lastReply?.speaker, call?.turns.length])

  async function act(work: () => Promise<unknown>) {
    setBusy(true); setNotice(null)
    try { await work(); await refresh() } catch (error) { fail(error) } finally { setBusy(false) }
  }

  useEffect(() => {
    if (!notice || notice.bad) return
    const id = window.setTimeout(() => setNotice(null), 7000)
    return () => window.clearTimeout(id)
  }, [notice])

  if (!state) {
    return (
      <main className="grid min-h-screen place-items-center bg-night p-6 text-center text-white">
        <div>
          <h1 className="text-4xl font-semibold">VisitSure</h1>
          {notice ? <><p role="alert" className="mt-3 text-coral">{notice.text}</p><button type="button" onClick={refresh} className="mt-4 min-h-11 rounded-md bg-mint px-5 font-semibold text-night">Try again</button></>
            : <p role="status" className="mt-2 text-night-soft">Loading tomorrow’s schedule…</p>}
        </div>
      </main>
    )
  }

  const locked = busy || running !== null || state.running
  const showWhy = (d: Decision) => setWhy({ title: d.customer_name ?? 'Waiting list', decisions: [d] })

  return (
    <>
      <Header state={state} locked={locked} running={running} onDay={() => act(api.runDay)} onCases={() => setShowCases(true)}
        onRace={() => act(async () => setRace(await api.doubleBook()))} onReset={() => act(api.reset)} />

      <main className="mx-auto grid max-w-[100rem] items-start gap-4 p-3 sm:p-6 lg:grid-cols-[minmax(0,1fr)_23rem] xl:grid-cols-[minmax(0,1fr)_28rem]">
        {/* On a phone the order is board, call and cases, then the rest. */}
        <div className="contents lg:grid lg:min-w-0 lg:gap-4">
          <Board state={state} onCallVisit={call?.waiting_for === 'wait_for_customer' ? call.visit_id : null}
            onSelect={(b) => api.why(b.visit_id).then((decisions) => setWhy({ title: b.customer, decisions }), fail)} />
          <div className="order-3 grid min-w-0 grid-cols-[minmax(0,1fr)] gap-4">
            <FlowGraph active={node} visited={visited} />
            <div className="grid items-start gap-4 xl:grid-cols-2">
              <DecisionFeed decisions={state.decisions} onWhy={showWhy} />
              <WaitingList state={state} />
            </div>
          </div>
        </div>
        <div className="order-2 grid min-w-0 grid-cols-[minmax(0,1fr)] gap-4">
          {call ? <CallPanel key={call.call_id} call={call} busy={locked} simulated={running !== null} speaking={speaking} onSpeaking={setSpeaking} onClose={() => openCall(null)}
              onTurn={(type, value) => act(() => api.turn(call.call_id, type, value))} onWhy={showWhy} />
            : <CustomerList state={state} busy={locked} onOpen={(c) => openCall(c.call_id)} onCall={(c) => act(async () => openCall((await api.startCall(c)).call_id))} />}
          <HumanQueue cases={state.cases} busy={locked} onResolve={(c, action) => act(() => api.resolve(c.id, action))} />
        </div>
      </main>

      <div role={notice?.bad ? 'alert' : 'status'} className="pointer-events-none fixed inset-x-3 bottom-4 z-10 flex justify-center">
        {(notice || running) && (
          <div className={`pointer-events-auto flex max-w-xl animate-arrive items-center gap-3 rounded-lg px-4 py-3 font-medium text-white shadow-[0_8px_28px_rgb(13_33_28/.35)] ${notice?.bad ? 'bg-danger' : 'bg-night'}`}>
            <Icon name={notice ? (notice.bad ? 'alert' : 'check') : 'phone'} className={`size-5 ${notice?.bad ? '' : 'text-mint'}`} />
            <p>{notice?.text ?? `${running} is running. Calls appear as they happen.`}</p>
            {notice && <button type="button" aria-label="Dismiss message" onClick={() => setNotice(null)} className="-mr-2 grid size-9 place-items-center rounded-md hover:bg-white/15"><Icon name="close" className="size-4" /></button>}
          </div>
        )}
      </div>

      {showCases && <CasesDialog scenarios={scenarios} results={results} onClose={() => setShowCases(false)} onRun={(n) => { setShowCases(false); act(() => api.runCase(n)) }} />}
      {why && <WhyDialog {...why} onClose={() => setWhy(null)} />}
      {race && <RaceDialog race={race} onClose={() => setRace(null)} />}
    </>
  )
}
