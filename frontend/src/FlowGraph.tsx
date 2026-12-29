// The same nodes and edges as backend/app/graph.py.
const NODES: Record<string, { x: number; y: number; label: string; doing: string; agent?: boolean }> = {
  start_call: { x: 80, y: 90, label: 'Start call', doing: 'Checking the do-not-call list, then greeting the customer.' },
  wait_for_customer: { x: 250, y: 90, label: 'Wait for reply', doing: 'Paused until the customer presses a key or speaks.' },
  calling_agent: { x: 430, y: 40, label: 'Calling agent', doing: 'Saving the key press or missed call.', agent: true },
  detail_agent: { x: 430, y: 140, label: 'Detail agent', doing: 'Turning the reply into structured JSON and checking for danger.', agent: true },
  decision_agent: { x: 610, y: 90, label: 'Decision agent', doing: 'Applying the rules and logging one reason.', agent: true },
  faq_agent: { x: 610, y: 190, label: 'FAQ answer', doing: 'Looking for the answer in the FAQ and price list.' },
  open_human_case: { x: 790, y: 40, label: 'Open case', doing: 'Adding this call to the human queue.' },
  human_review: { x: 960, y: 40, label: 'Human review', doing: 'Paused until a person decides.' },
  refill_slots: { x: 960, y: 140, label: 'Refill slots', doing: 'Offering any freed slot to the waiting list.' },
}
const EDGES = [
  'M140 90H188', 'M310 80C340 65 345 40 368 40', 'M310 100C340 115 345 140 368 140', 'M492 40C525 40 530 65 550 78',
  'M492 140C525 140 530 115 550 102', 'M610 112V168', 'M548 190H250V114', 'M672 80C700 65 705 40 728 40', 'M852 40H898',
  'M960 62V118', 'M672 100C760 110 800 140 898 140', 'M625 68V-18H80V66', 'M595 68V0H250V66',
]

export function FlowGraph({ active, visited }: { active: string | null; visited: string[] }) {
  return (
    <section aria-label="Agent graph" className="rounded-xl bg-panel p-4 sm:p-6">
      <h2 className="text-xl font-semibold">Inside the agent</h2>
      <p aria-live="polite" className="mt-0.5 min-h-6 text-soft">{active ? NODES[active]?.doing : 'Start a call to watch each step light up.'}</p>
      <div className="mt-2 overflow-x-auto" tabIndex={0} role="group" aria-label="Agent graph drawing">
        <svg viewBox="14 -26 1012 242" className="w-full min-w-[40rem]" role="img" aria-label={active ? `Active step: ${NODES[active]?.label}` : 'No active step'}>
          <defs><marker id="arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L8 4L0 8Z" fill="#87978f" /></marker></defs>
          {EDGES.map((d) => <path key={d} d={d} fill="none" stroke="#87978f" strokeWidth="1.5" markerEnd="url(#arrow)" />)}
          {Object.entries(NODES).map(([name, node]) => {
            const on = name === active
            const seen = visited.includes(name)
            return (
              <g key={name}>
                {on && <rect x={node.x - 67} y={node.y - 27} width="134" height="54" rx="11" fill="none" stroke="var(--color-mint)" strokeWidth="4" />}
                <rect x={node.x - 61} y={node.y - 21} width="122" height="42" rx="7" className="transition-colors duration-200"
                  fill={on ? 'var(--color-accent)' : seen ? 'var(--color-accent-soft)' : '#fff'} stroke={on || seen ? 'var(--color-accent)' : '#87978f'} strokeWidth={node.agent ? 2 : 1} />
                <text x={node.x} y={node.y + 5} textAnchor="middle" fontSize="15" fontWeight={node.agent ? 650 : 500} fill={on ? '#fff' : 'var(--color-ink)'}>{node.label}</text>
              </g>
            )
          })}
        </svg>
      </div>
    </section>
  )
}
