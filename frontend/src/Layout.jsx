import { LogOut } from 'lucide-react'
import { Suspense } from 'react'
import { Link, Navigate, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { api, session } from './api'
import { Logo } from './Logo'
import { AppContext, itemWords, Loading, Problem, useLoad } from './ui'

const LINKS = [
  ['/', 'Dashboard'],
  ['/follow-ups', 'Follow-ups'],
  ['/enquiries', 'Enquiries'],
  ['/capture', 'Add customers'],
  ['/products', 'Products'],
  ['/how-it-works', 'How it works'],
  ['/settings', 'Settings'],
]

export default function Layout() {
  if (!session.token) return <Navigate to="/login" replace />
  return <Shell />
}

function Shell() {
  const navigate = useNavigate()
  const me = useLoad('/me')
  const options = useLoad('/options')

  const signOut = () => {
    session.end()
    navigate('/login')
  }

  const openDemo = async (category) => {
    try {
      const { token } = await api('/auth/demo', { method: 'POST', body: { category } })
      session.start(token)
      location.assign('/')
    } catch (e) {
      alert(e.message)
    }
  }
  const demos = options.data?.demos ?? []

  return (
    <div className="min-h-dvh">
      <header className="no-print border-b border-line bg-cream">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-x-8 px-4 pt-3 sm:px-6 xl:flex-nowrap xl:py-3">
          <Link to="/" aria-label="Zappr dashboard" className="rounded">
            <Logo />
          </Link>
          <nav className="order-last -mx-4 flex w-[calc(100%+2rem)] gap-6 overflow-x-auto px-4 [scrollbar-width:none] sm:-mx-6 sm:w-[calc(100%+3rem)] sm:px-6 xl:order-none xl:mx-0 xl:w-auto xl:px-0">
            {LINKS.map(([to, label]) => (
              <NavLink
                key={to}
                to={to}
                end={to === '/'}
                className={({ isActive }) =>
                  `flex min-h-11 items-center border-b-2 whitespace-nowrap transition-colors ${isActive ? 'border-gold text-maroon' : 'border-transparent text-soft hover:text-maroon'}`
                }
              >
                {to === '/products' ? itemWords(me.data?.category).many : label}
              </NavLink>
            ))}
          </nav>
          <div className="flex min-w-0 items-center gap-1">
            <span className="min-w-0 text-right leading-tight">
              <span className="block max-w-44 truncate font-medium">{me.data?.name}</span>
              {me.data?.is_demo && demos.length > 1 ? (
                <select aria-label="Switch demo shop" className="max-w-44 cursor-pointer bg-transparent text-sm text-soft hover:text-maroon" value={me.data.category} onChange={(e) => openDemo(e.target.value)}>
                  {demos.map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              ) : (
                <span className="block text-sm text-soft">{me.data?.category}</span>
              )}
            </span>
            <button type="button" onClick={signOut} aria-label="Log out" title="Log out" className="-mr-2 grid size-11 place-items-center rounded-full text-soft hover:bg-sand hover:text-maroon">
              <LogOut size={18} />
            </button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
        <Problem>{me.error || options.error}</Problem>
        {me.data && options.data && (
          <AppContext value={{ me: me.data, reloadMe: me.reload, options: { ...options.data, reasons: me.data.reasons } }}>
            <Suspense fallback={<Loading />}>
              <Outlet />
            </Suspense>
          </AppContext>
        )}
      </main>
    </div>
  )
}
