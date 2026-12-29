import { useEffect, useRef, type ReactNode } from 'react'
import { SLOT_LABEL, type Decision, type Race } from './api'
import { Icon } from './Icon'

export function Dialog({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => { ref.current?.showModal() }, [])
  return (
    <dialog ref={ref} onClose={onClose} onClick={(e) => { if (e.target === ref.current) ref.current?.close() }} aria-label={title}
      className="m-auto w-[min(44rem,calc(100vw-1.5rem))] animate-arrive rounded-xl bg-panel p-0 text-ink backdrop:bg-night/70">
      <div className="max-h-[85vh] overflow-y-auto p-5 sm:p-7">
        <div className="flex items-start justify-between gap-4">
          <h2 className="text-2xl font-semibold leading-tight">{title}</h2>
          <button type="button" aria-label="Close" onClick={() => ref.current?.close()} className="-mr-2 -mt-1 grid size-11 shrink-0 place-items-center rounded-md transition-colors hover:bg-page"><Icon name="close" /></button>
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

function understood(data: Record<string, unknown>): string {
  const facts = Object.entries(data).filter(([key, value]) => value && key !== 'missing_fields')
  return facts.map(([key, value]) => `${key.replaceAll('_', ' ')}: ${value === true ? 'yes' : key === 'preferred_slot' ? SLOT_LABEL[String(value)] : String(value).replaceAll('_', ' ')}`).join(', ')
}

function Step({ title, children }: { title: string; children: ReactNode }) {
  return (
    <li className="relative pb-4 pl-7 last:pb-0 before:absolute before:left-[5px] before:top-4 before:h-full before:w-0.5 before:bg-line last:before:hidden">
      <span aria-hidden="true" className="absolute left-0 top-1.5 size-3 rounded-full bg-accent" />
      <h4 className="text-sm font-medium text-soft">{title}</h4><div className="font-medium">{children}</div>
    </li>
  )
}

export function WhyDialog({ title, decisions, onClose }: { title: string; decisions: Decision[]; onClose: () => void }) {
  return (
    <Dialog title={title} onClose={onClose}>
      {!decisions.length && <p className="mt-3 text-soft">No decision yet. This customer has not been called.</p>}
      {decisions.map((d, i) => (
        <article key={i} className="mt-5 border-t border-line pt-5">
          <h3 className={`mb-4 text-xl font-semibold leading-snug ${d.code === 'DANGER' ? 'text-danger' : ''}`}>{d.reason}</h3>
          <ol>
            <Step title="The customer said">{saidText(d.customer_said)}</Step>
            {d.extraction && (
              <Step title="The model understood">{understood(d.extraction)}
                <details className="mt-1 font-normal"><summary className="cursor-pointer text-sm text-accent">Show the JSON</summary><pre className="mt-2 overflow-x-auto rounded-lg bg-night p-3 text-sm text-mint">{JSON.stringify(d.extraction, null, 2)}</pre></details>
              </Step>
            )}
            <Step title="The rule that applied"><code className="rounded bg-page px-1.5 py-0.5 text-sm">{d.code}</code></Step>
            {d.source_ids?.length ? <Step title="The source">{d.source_ids.join(', ')}</Step> : null}
            <Step title="The action"><span className="inline-block first-letter:uppercase">{d.action.replaceAll('_', ' ')}</span></Step>
          </ol>
        </article>
      ))}
    </Dialog>
  )
}

export function RaceDialog({ race, onClose }: { race: Race; onClose: () => void }) {
  return (
    <Dialog title="Two customers, one slot" onClose={onClose}>
      <p className="mt-1 text-soft">Two transactions asked PostgreSQL for the same technician and time at the same moment.</p>
      <div className="mt-5 grid gap-3 sm:grid-cols-2">
        {race.results.map((r, i) => (
          <div key={r.visit_id} className={`rounded-lg p-4 ${r.accepted ? 'bg-accent text-white' : 'bg-danger-soft text-danger'}`}>
            <p className="font-medium">Request {i + 1}</p>
            <p className="mt-1 flex items-center gap-2 text-3xl font-semibold"><Icon name={r.accepted ? 'check' : 'close'} className="size-8" />{r.accepted ? 'Accepted' : 'Rejected'}</p>
            <p className="mt-2 text-sm">{r.message}</p>
          </div>
        ))}
      </div>
      <p className="mt-5 text-lg">Bookings saved for that slot: <strong>{race.rows_in_database}</strong></p>
      <p className="mt-1">The unique index <code className="break-words rounded bg-page px-1.5 py-0.5 text-sm">{race.index}</code> blocked the other one.</p>
      <p className="mt-2 text-sm text-soft">This test uses the day after tomorrow and removes its own data, so your schedule is unchanged.</p>
    </Dialog>
  )
}

export type CaseResults = Record<number, Record<string, boolean>>

export function CasesDialog({ scenarios, results, onRun, onClose }: { scenarios: { number: number; title: string }[]; results: CaseResults; onRun: (n: number) => void; onClose: () => void }) {
  return (
    <Dialog title="The 8 test cases" onClose={onClose}>
      <p className="mt-1 text-soft">Each one resets the data, then plays a real call through the agents.</p>
      <ul className="mt-4 divide-y divide-line">
        {scenarios.map((s) => {
          const checks = results[s.number] && Object.entries(results[s.number])
          const failed = checks?.filter(([, ok]) => !ok).length
          return (
            <li key={s.number} className="flex items-start gap-4 py-3">
              <span className="w-6 pt-1 text-2xl font-semibold leading-none text-accent">{s.number}</span>
              <div className="min-w-0 flex-1">
                <p className="text-lg font-medium leading-snug">{s.title}</p>
                {checks && <details className="text-sm"><summary className={`cursor-pointer font-semibold ${failed ? 'text-danger' : 'text-accent'}`}>{failed ? `${failed} of ${checks.length} checks failed` : `Passed all ${checks.length} checks`}</summary>
                  <ul className="mt-1 text-soft">{checks.map(([name, ok]) => <li key={name} className="flex items-start gap-1.5"><Icon name={ok ? 'check' : 'close'} className={`mt-0.5 size-4 ${ok ? 'text-accent' : 'text-danger'}`} />{name}</li>)}</ul></details>}
              </div>
              <button type="button" onClick={() => onRun(s.number)} aria-label={`Run case ${s.number}`} className="flex min-h-10 items-center gap-2 rounded-md bg-accent px-3.5 font-semibold text-white transition-colors hover:bg-night"><Icon name="play" className="size-3.5" />Run</button>
            </li>
          )
        })}
      </ul>
    </Dialog>
  )
}
