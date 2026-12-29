import { useEffect, useState } from 'react'
import { auth, type User, type Workspace } from './api'
import App from './App'
import { CustomerPage } from './CustomerPage'
import { Icon, type IconName } from './Icon'
import { SignIn } from './SignIn'
import { TeamBookingsPage } from './TeamBookingsPage'

type Tab = 'bookings' | Workspace
const TABS: { id: Tab; label: string; icon: IconName }[] = [
  { id: 'bookings', label: 'Bookings', icon: 'calendar' }, { id: 'live', label: 'Tomorrow’s calls', icon: 'phone' }, { id: 'demo', label: 'Simulation', icon: 'play' },
]

export default function Root() {
  const [user, setUser] = useState<User | null | undefined>(undefined) // undefined: not known yet
  const [tab, setTab] = useState<Tab>('bookings')
  const [problem, setProblem] = useState('')

  useEffect(() => {
    auth.me().then(setUser, (error) => { setProblem(error.message); setUser(null) })
    const signedOut = () => setUser(null)
    window.addEventListener('signed-out', signedOut)
    return () => window.removeEventListener('signed-out', signedOut)
  }, [])

  if (user === undefined) return <main className="grid min-h-screen place-items-center bg-night text-night-soft"><p role="status">Loading VisitSure…</p></main>
  if (user === null) return <SignIn problem={problem} onDone={(next) => { setProblem(''); setTab('bookings'); setUser(next) }} />

  return (
    <>
      <div className="on-night bg-night text-white">
        <div className={`mx-auto flex ${user.role === 'customer' ? 'max-w-[80rem]' : 'max-w-[100rem]'} flex-wrap items-center gap-x-8 gap-y-2 px-4 py-3 sm:px-6`}>
          <Logo />
          {user.role === 'team' && (
            <nav aria-label="Main" className="order-3 flex w-full gap-1 overflow-x-auto md:order-none md:w-auto">
              {TABS.map((t) => (
                <button key={t.id} type="button" aria-current={tab === t.id ? 'page' : undefined} onClick={() => setTab(t.id)}
                  className={`flex min-h-11 shrink-0 items-center gap-2 rounded-md px-3 font-semibold transition-colors ${tab === t.id ? 'bg-night-raised text-mint' : 'text-night-soft hover:text-white'}`}><Icon name={t.icon} className="size-[1.15rem] max-sm:hidden" />{t.label}</button>
              ))}
            </nav>
          )}
          <div className="ml-auto flex items-center gap-3">
            <span className="text-night-soft max-sm:hidden">{user.name}</span>
            <button type="button" onClick={() => auth.logout().finally(() => setUser(null))} className="min-h-10 rounded-md border border-night-line px-3 font-medium transition-colors hover:border-mint hover:text-mint">Sign out</button>
          </div>
        </div>
      </div>
      {user.role === 'customer' ? <CustomerPage user={user} /> : tab === 'bookings' ? <TeamBookingsPage onCalls={() => setTab('live')} /> : <App key={tab} workspace={tab} />}
    </>
  )
}

export function Logo() {
  return <p className="flex items-center gap-2.5 text-xl font-semibold"><span className="grid size-8 place-items-center rounded-md bg-mint text-night"><Icon name="check" /></span>VisitSure</p>
}
