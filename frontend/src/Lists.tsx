import { SLOT_LABEL, type Case, type CallSummary, type State, type ToCall } from './api'

const CASE_NAMES: Record<string, string> = {
  DANGER: 'Danger reported', OPT_OUT: 'Asked not to be called', NO_ANSWER_LIMIT: 'Did not answer', WRONG_KEY_LIMIT: 'Pressed wrong keys',
  SLOT_STILL_UNCLEAR: 'Time still unclear', DETAILS_STILL_MISSING: 'Details still missing', MENU_NOT_ANSWERED: 'Did not choose an option',
  NO_FREE_SLOTS: 'No free slot', QUESTION: 'Unanswered question', SYSTEM_FAILURE: 'System error during call',
}

export function HumanQueue({ cases, busy, onResolve }: { cases: Case[]; busy: boolean; onResolve: (c: Case, action: string) => void }) {
  return (
    <section aria-label="Cases for a person" className="rounded-lg bg-panel p-4 sm:p-6">
      <h2 className="text-lg font-semibold">Needs a person <span className="font-normal text-soft">{cases.length || ''}</span></h2>
      {!cases.length && <p className="mt-2 text-soft">Nothing is waiting. Unclear and urgent calls will appear here.</p>}
      <ul className="mt-2 divide-y divide-line">
        {cases.map((c) => (
          <li key={c.id} className="py-3">
            <p className={`font-semibold ${c.priority === 1 ? '-mx-2 rounded bg-danger-soft px-2 py-1 text-danger' : 'text-warn'}`}>{CASE_NAMES[c.kind] ?? c.kind}: {c.customer_name}</p>
            <p className="mt-1 text-sm">{c.reason}</p>
            {c.customer_said?.type === 'speech' && <p className="mt-1 text-sm text-soft">Customer said: “{c.customer_said.value}”</p>}
            {!c.may_call && <p className="mt-1 text-sm font-semibold text-danger">Do not call this customer.</p>}
            <div className="mt-2 flex gap-2 text-sm font-semibold">
              {c.kind === 'QUESTION'
                ? <button type="button" disabled={busy} onClick={() => onResolve(c, 'answered')} className="min-h-10 rounded border border-accent px-3 text-accent">Mark as answered</button>
                : <>
                    <button type="button" disabled={busy} onClick={() => onResolve(c, 'keep')} className="min-h-10 rounded border border-accent px-3 text-accent">Keep visit</button>
                    <button type="button" disabled={busy} onClick={() => onResolve(c, 'release')} className="min-h-10 rounded border border-line px-3">Release slot</button>
                  </>}
            </div>
          </li>
        ))}
      </ul>
    </section>
  )
}

export function CustomerList({ state, busy, onCall, onOpen }: { state: State; busy: boolean; onCall: (c: ToCall) => void; onOpen: (c: CallSummary) => void }) {
  const withPerson = new Set(state.cases.map((c) => c.visit_id))
  const toCall = state.to_call.filter((c) => !withPerson.has(c.visit_id))
  return (
    <section aria-label="Customers" className="rounded-lg bg-panel p-4 sm:p-6">
      <h2 className="text-lg font-semibold">Customers to call</h2>
      {!toCall.length && <p className="mt-2 text-soft">Everyone has been called. Reset the data to start again.</p>}
      <ul className="mt-2 max-h-96 divide-y divide-line overflow-y-auto pr-1">
        {[...toCall].sort((a, b) => Number(b.waiting_id !== null) - Number(a.waiting_id !== null)).map((c) => (
          <li key={c.visit_id} className="flex items-center justify-between gap-3 py-2">
            <div className="min-w-0">
              <p className="font-semibold leading-tight">{c.name}{c.waiting_id && <span className="ml-2 text-sm font-medium text-accent">Waiting list, slot held</span>}</p>
              <p className="text-sm text-soft">{c.appliance}, {SLOT_LABEL[c.slot]}, {c.language === 'hi' ? 'हिंदी' : 'English'}</p>
            </div>
            <button type="button" disabled={busy} onClick={() => onCall(c)} aria-label={`Call ${c.name}`} className="min-h-10 shrink-0 rounded bg-accent px-4 font-semibold text-white">Call</button>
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
    <section aria-label="Waiting list" className="rounded-lg bg-panel p-4 sm:p-6">
      <h2 className="text-lg font-semibold">Waiting list</h2>
      <table className="mt-2 w-full text-left text-sm">
        <thead className="text-soft"><tr><th className="py-1 font-medium">Customer</th><th className="pr-3 font-medium">Priority</th><th className="pr-3 font-medium">Prefers</th><th className="font-medium">Status</th></tr></thead>
        <tbody>
          {state.waiting.map((w) => (
            <tr key={w.id} className="border-t border-line align-top">
              <td className="py-2 pr-2 font-medium">{w.name}</td><td className="py-2">{w.priority}</td><td className="py-2 pr-3">{w.preferred_slots.map((s) => <span key={s} className="block whitespace-nowrap">{SLOT_LABEL[s]}</span>)}</td>
              <td className={`py-2 ${w.status === 'booked' ? 'font-semibold text-accent' : ''}`}>{names[w.status]}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  )
}
