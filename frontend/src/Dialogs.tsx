import { useEffect, useRef, type ReactNode } from 'react'
import type { Decision, Race } from './api'

function Dialog({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => { ref.current?.showModal() }, [])
  return (
    <dialog ref={ref} onClose={onClose} onClick={(e) => { if (e.target === ref.current) ref.current?.close() }} aria-label={title}
      className="m-auto w-[min(42rem,calc(100vw-2rem))] rounded-lg bg-panel p-0 text-ink backdrop:bg-ink/50">
      <div className="max-h-[80vh] overflow-y-auto p-5 sm:p-7">
        <div className="flex items-start justify-between gap-4">
          <h2 className="text-2xl font-semibold leading-tight">{title}</h2>
          <button type="button" onClick={() => ref.current?.close()} className="min-h-10 rounded border border-line px-3 font-medium">Close</button>
        </div>
        {children}
      </div>
    </dialog>
  )
}

function saidText(said: Decision['customer_said']): string {
  if (!said) return 'Nothing. This step was not a customer reply.'
  return said.type === 'key' ? `Pressed ${said.value}` : said.type === 'no_answer' ? 'No answer' : `“${said.value}”`
}

export function WhyDialog({ title, decisions, onClose }: { title: string; decisions: Decision[]; onClose: () => void }) {
  return (
    <Dialog title={title} onClose={onClose}>
      {!decisions.length && <p className="mt-4 text-soft">No decision yet. This customer has not been called.</p>}
      {decisions.map((d, i) => (
        <article key={i} className="mt-5 border-t border-line pt-5">
          <p className="text-lg font-semibold">{d.reason}</p>
          <dl className="mt-3 grid gap-x-4 gap-y-2 sm:grid-cols-[9rem_1fr]">
            <dt className="font-medium text-soft">Customer said</dt><dd>{saidText(d.customer_said)}</dd>
            <dt className="font-medium text-soft">Rule used</dt><dd>{d.code}</dd>
            <dt className="font-medium text-soft">Action</dt><dd>{d.action.replaceAll('_', ' ')}, by the {d.agent.replaceAll('_', ' ')}</dd>
            {d.source_ids?.length ? <><dt className="font-medium text-soft">Source</dt><dd>{d.source_ids.join(', ')}</dd></> : null}
          </dl>
          {d.extraction && <pre className="mt-3 overflow-x-auto rounded bg-page p-3 text-sm">{JSON.stringify(d.extraction, null, 2)}</pre>}
        </article>
      ))}
    </Dialog>
  )
}

export function RaceDialog({ race, onClose }: { race: Race; onClose: () => void }) {
  return (
    <Dialog title="Two requests, one slot" onClose={onClose}>
      <p className="mt-2">Two transactions asked PostgreSQL for the same technician and time at the same moment.</p>
      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        {race.results.map((r, i) => (
          <div key={r.visit_id} className={`rounded-md p-4 ${r.accepted ? 'bg-accent text-white' : 'bg-danger-soft text-danger'}`}>
            <p className="text-sm font-medium">Request {i + 1}, {r.ms} ms</p>
            <p className="text-xl font-semibold">{r.accepted ? 'Accepted' : 'Rejected'}</p>
            <p className="mt-1 text-sm">{r.message}</p>
          </div>
        ))}
      </div>
      <p className="mt-4">Bookings saved for that slot: <strong>{race.rows_in_database}</strong>. The unique index <code className="rounded bg-page px-1">{race.index}</code> blocked the other one.</p>
      <p className="mt-1 text-sm text-soft">This test uses the day after tomorrow and removes its own data, so your schedule is unchanged.</p>
    </Dialog>
  )
}
