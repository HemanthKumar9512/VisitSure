import { SLOT_LABEL, type Case, type CallSummary, type Decision, type State, type ToCall } from './api'
import { Icon } from './Icon'

const CASE_NAMES: Record<string, string> = {
  DANGER: 'Danger reported', OPT_OUT: 'Asked not to be called', NO_ANSWER_LIMIT: 'Did not answer', WRONG_KEY_LIMIT: 'Pressed wrong keys',
  SLOT_STILL_UNCLEAR: 'Time still unclear', DETAILS_STILL_MISSING: 'Details still missing', MENU_NOT_ANSWERED: 'Did not choose an option',
  NO_FREE_SLOTS: 'No free slot', QUESTION: 'Unanswered question', SYSTEM_FAILURE: 'System error during call',
}
const PANEL = 'rounded-xl bg-panel p-4 sm:p-6'

export function HumanQueue({ cases, busy, onResolve }: { cases: Case[]; busy: boolean; onResolve: (c: Case, action: string) => void }) {
  const action = 'min-h-10 rounded-md px-3.5 font-semibold transition-colors'
  return (
    <section aria-label="Cases for a person" className={PANEL}>
      <h2 className="flex items-center gap-2 text-xl font-semibold">Needs a person {cases.length > 0 && <span className="rounded-full bg-amber px-2.5 text-base tabular-nums">{cases.length}</span>}</h2>
      {!cases.length && <p className="mt-1 text-soft">All clear. Urgent and unclear calls land here, most urgent first.</p>}
      <ul className="mt-3 grid gap-3">
        {cases.map((c) => (
          <li key={c.id} className={`animate-arrive rounded-lg p-3.5 ${c.priority === 1 ? 'bg-danger-soft' : 'bg-page'}`}>
            <p className={`flex items-center gap-2 font-semibold ${c.priority === 1 ? 'text-danger' : ''}`}><Icon name={c.priority === 1 ? 'alert' : 'person'} className="size-[1.15rem]" />{c.customer_name}</p>
            <p className="mt-0.5 font-medium">{CASE_NAMES[c.kind] ?? c.kind}</p>
            <p className="mt-1 text-sm leading-snug text-soft">{c.customer_said?.type === 'speech' ? <>“{c.customer_said.value}”</> : c.reason}</p>
            {!c.may_call && <p className="mt-1 text-sm font-semibold text-danger">Do not call this customer.</p>}
            <div className="mt-3 flex gap-2 text-sm">
              {c.kind === 'QUESTION'
                ? <button type="button" disabled={busy} onClick={() => onResolve(c, 'answered')} className={`${action} bg-accent text-white enabled:hover:bg-night`}>Mark as answered</button>
                : <>
                    <button type="button" disabled={busy} onClick={() => onResolve(c, 'keep')} className={`${action} bg-accent text-white enabled:hover:bg-night`}>Keep visit</button>
                    <button type="button" disabled={busy} onClick={() => onResolve(c, 'release')} className={`${action} border border-soft/60 enabled:hover:border-ink`}>Release slot</button>
                  </>}
            </div>
          </li>
        ))}
      </ul>
    </section>
  )
}

export function CustomerList({ state, demo, busy, onCall, onOpen }: { state: State; demo: boolean; busy: boolean; onCall: (c: ToCall) => void; onOpen: (c: CallSummary) => void }) {
  const withPerson = new Set(state.cases.map((c) => c.visit_id))
  const toCall = state.to_call.filter((c) => !withPerson.has(c.visit_id)).sort((a, b) => Number(b.waiting_id !== null) - Number(a.waiting_id !== null))
  return (
    <section aria-label="Customers" className={PANEL}>
      <h2 className="text-xl font-semibold">Make a call</h2>
      <p className="mt-0.5 text-soft">{toCall.length ? 'Pick a customer. The call is simulated, so you answer as them.' : demo ? 'Everyone has been called. Press Reset to start again.' : 'No approved visits for tomorrow are waiting for a call.'}</p>
      <ul className="-mx-2 mt-2 max-h-[26rem] overflow-y-auto">
        {toCall.map((c) => (
          <li key={c.visit_id}>
            <button type="button" disabled={busy} onClick={() => onCall(c)} aria-label={`Call ${c.name}`} className="group flex w-full items-center gap-3 rounded-lg px-2 py-2 text-left transition-colors enabled:hover:bg-accent-soft">
              <span className="min-w-0 flex-1">
                <span className="block font-semibold leading-tight">{c.name}</span>
                <span className="block text-sm text-soft">{c.appliance}, {SLOT_LABEL[c.slot]}</span>
                {c.waiting_id && <span className="block text-sm font-semibold text-accent">Waiting list, slot held</span>}
              </span>
              <span className="text-sm text-soft">{c.language === 'hi' ? 'हिंदी' : 'English'}</span>
              <span className="grid size-10 shrink-0 place-items-center rounded-full bg-accent text-white transition-colors group-hover:bg-night"><Icon name="phone" className="size-[1.15rem]" /></span>
            </button>
          </li>
        ))}
      </ul>
      {state.calls.length > 0 && (
        <details className="mt-3 border-t border-line pt-3">
          <summary className="min-h-8 cursor-pointer font-medium">Earlier calls ({state.calls.length})</summary>
          <ul className="mt-1 max-h-60 overflow-y-auto">
            {state.calls.map((c) => <li key={c.call_id}><button type="button" onClick={() => onOpen(c)} className="min-h-9 text-accent underline underline-offset-4">{c.customer_name}</button></li>)}
          </ul>
        </details>
      )}
    </section>
  )
}

export function WaitingList({ state }: { state: State }) {
  const names: Record<string, string> = { waiting: 'Waiting', offered: 'Slot held', booked: 'Booked', declined: 'Declined', no_answer: 'No answer' }
  return (
    <section aria-label="Waiting list" className={PANEL}>
      <h2 className="text-xl font-semibold">Waiting list</h2>
      <p className="mt-0.5 text-soft">First in line for any slot that opens up.</p>
      <ul className="mt-2 divide-y divide-line">
        {state.waiting.map((w) => (
          <li key={w.id} className="flex items-start justify-between gap-3 py-2.5">
            <div><p className="font-semibold leading-tight">{w.name}</p><p className="text-sm text-soft">Priority {w.priority}, prefers {w.preferred_slots.map((s) => SLOT_LABEL[s]).join(' or ')}</p></div>
            <p className={`flex shrink-0 items-center gap-1 text-sm font-semibold ${w.status === 'booked' || w.status === 'offered' ? 'text-accent' : 'text-soft'}`}>{w.status === 'booked' && <Icon name="check" className="size-4" />}{names[w.status]}</p>
          </li>
        ))}
      </ul>
    </section>
  )
}

export function DecisionFeed({ decisions, onWhy }: { decisions: Decision[]; onWhy: (d: Decision) => void }) {
  return (
    <section aria-label="Decision feed" className={PANEL}>
      <h2 className="text-xl font-semibold">Every decision, with its reason</h2>
      {!decisions.length && <p className="mt-0.5 text-soft">Decisions appear here as calls happen.</p>}
      <ul className="-mx-2 mt-2 max-h-80 overflow-y-auto">
        {decisions.map((d) => (
          <li key={d.created_at + d.code}>
            <button type="button" onClick={() => onWhy(d)} className="w-full animate-arrive rounded-lg px-2 py-2 text-left transition-colors hover:bg-accent-soft">
              <span className="block font-semibold leading-tight">{d.customer_name ?? 'Waiting list'}</span>
              <span className={`block text-sm leading-snug ${d.code === 'DANGER' ? 'font-medium text-danger' : 'text-soft'}`}>{d.reason}</span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}
