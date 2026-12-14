import { LogOut } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { adminSession, api, shortDate } from '../api'
import { Logo } from '../Logo'
import { Button, Card, Field, Loading, PageTitle, Panel, Problem, ScoreLine, useLoad } from '../ui'

/** For the person who runs Zappr itself. Shows counts only, never a shop's customers. */
export default function Admin() {
  const [inside, setInside] = useState(Boolean(adminSession.token))
  const leave = () => {
    adminSession.end()
    setInside(false)
  }
  return (
    <div className="min-h-dvh">
      <header className="border-b border-line bg-cream">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <Link to={inside ? '/admin' : '/login'} aria-label="Zappr" className="rounded"><Logo /></Link>
          <div className="flex items-center gap-1">
            <span className="text-soft">Admin</span>
            {inside && (
              <button type="button" onClick={leave} aria-label="Log out" title="Log out" className="-mr-2 grid size-11 place-items-center rounded-full text-soft hover:bg-sand hover:text-maroon">
                <LogOut size={18} />
              </button>
            )}
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6">{inside ? <Overview /> : <AdminLogin onDone={() => setInside(true)} />}</main>
    </div>
  )
}

function AdminLogin({ onDone }) {
  const { data, error } = useLoad('/admin/status')
  const [problem, setProblem] = useState('')
  const [busy, setBusy] = useState(false)
  const submit = async (event) => {
    event.preventDefault()
    const body = Object.fromEntries(new FormData(event.currentTarget))
    setBusy(true)
    setProblem('')
    try {
      adminSession.start((await api('/admin/login', { method: 'POST', body })).token)
      onDone()
    } catch (e) {
      setProblem(e.message)
      setBusy(false)
    }
  }
  if (!data) return error ? <Problem>{error}</Problem> : <Loading />
  return (
    <div className="mx-auto max-w-md py-8">
      <h1 className="text-3xl">Zappr admin</h1>
      {!data.allowed ? (
        <p className="mt-4">The admin page only opens on the computer that runs Zappr.</p>
      ) : !data.ready ? (
        <div className="mt-4 space-y-3">
          <p>The admin login is not set up yet.</p>
          <ol className="list-decimal space-y-2 pl-5">
            <li>Open the file backend\.env in Notepad.</li>
            <li>Put your email after ADMIN_EMAIL= and a new password after ADMIN_PASSWORD=. Use at least 8 letters and numbers, and not your Gmail password.</li>
            <li>Save, close the Zappr window and double-click start.bat again.</li>
          </ol>
        </div>
      ) : (
        <form onSubmit={submit} className="mt-6 space-y-4">
          <Field label="Admin email" name="email" type="email" required autoComplete="username" />
          <Field label="Password" name="password" type="password" required autoComplete="current-password" />
          <Problem>{problem}</Problem>
          <Button type="submit" busy={busy} className="w-full">{busy ? 'Please wait...' : 'Log in'}</Button>
        </form>
      )}
    </div>
  )
}

function Overview() {
  const { data, error, reload } = useLoad('/admin/overview')
  const [asking, setAsking] = useState(null)
  const [problem, setProblem] = useState('')
  const setBlocked = async (shop, blocked) => {
    setProblem('')
    setAsking(null)
    try {
      await api(`/admin/businesses/${shop.id}`, { method: 'PUT', body: { blocked } })
      await reload()
    } catch (e) {
      setProblem(e.message)
    }
  }
  if (!data) return error ? <Problem>{error}</Problem> : <Loading />
  const { totals, businesses, gemini, email } = data
  const tiles = [
    ['Registered businesses', totals.registered, `${totals.demos} demo ${totals.demos === 1 ? 'shop' : 'shops'} not counted`],
    ['Enquiries', totals.enquiries, `${totals.samples} are samples`],
    ['Follow-ups made', totals.follow_ups, 'Samples included'],
    ['Customers recovered', totals.recovered, 'Samples included'],
  ]
  return (
    <>
      <PageTitle title="All businesses" text="You see counts only. Customer names, phone numbers, emails and messages stay private to each business.">
        <Button look="line" onClick={reload}>Refresh</Button>
      </PageTitle>
      <div className="mb-4"><Problem>{problem || error}</Problem></div>
      <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-xl border border-line bg-line lg:grid-cols-4">
        {tiles.map(([label, value, hint]) => (
          <div key={label} className="bg-paper p-5">
            <dt className="text-soft">{label}</dt>
            <dd className="font-brand text-4xl text-maroon tabular-nums">{value.toLocaleString('en-IN')}</dd>
            <dd className="text-sm text-soft">{hint}</dd>
          </div>
        ))}
      </dl>

      <section className="mt-6 overflow-x-auto rounded-xl border border-line bg-paper">
        <table className="w-full min-w-[46rem] text-left">
          <thead className="border-b border-line text-sm text-soft">
            <tr>
              {['Business', 'Type', 'Joined', 'Enquiries', 'Follow-ups', 'Recovered', 'Status', ''].map((h, i) => (
                <th key={h || 'action'} className={`px-4 py-3 font-medium ${i >= 3 && i <= 5 ? 'text-right' : ''}`}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {businesses.map((b) => (
              <tr key={b.id}>
                <td className="max-w-64 px-4 py-2 font-medium break-words">{b.name} {b.is_demo && <span className="ml-1 rounded-full bg-sand px-2 py-0.5 text-sm font-normal text-soft">Demo</span>}</td>
                <td className="px-4 py-2">{b.category}</td>
                <td className="px-4 py-2 whitespace-nowrap">{shortDate(b.joined)}</td>
                <td className="px-4 py-2 text-right tabular-nums">{b.enquiries}</td>
                <td className="px-4 py-2 text-right tabular-nums">{b.follow_ups}</td>
                <td className="px-4 py-2 text-right tabular-nums">{b.recovered}</td>
                <td className={`px-4 py-2 ${b.blocked ? 'font-medium text-maroon' : 'text-soft'}`}>{b.blocked ? 'Blocked' : 'Active'}</td>
                <td className="px-2 py-2 text-right">
                  {b.blocked ? (
                    <Button look="line" onClick={() => setBlocked(b, false)} aria-label={`Unblock ${b.name}`}>Unblock</Button>
                  ) : (
                    <Button look="plain" onClick={() => setAsking(b)} aria-label={`Block ${b.name}`}>Block</Button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <div className="mt-6 grid gap-6 md:grid-cols-2">
        <Card title="Gemini today">
          <p>{gemini.answered} requests answered, {gemini.failed} not answered.</p>
          <p className="mt-1 text-soft">
            {!gemini.enabled ? 'No key added. Every shop gets our own templates.' : gemini.working ? 'Working now. One request can write up to 8 messages.' : `Resting now: ${gemini.error}. Shops get our own templates until it is back.`}
          </p>
        </Card>
        <Card title="Emails in the last 24 hours">
          {email.ready ? (
            <>
              <p>{email.sent} of {email.limit} sent. All shops share this limit.</p>
              <ScoreLine value={email.sent} max={email.limit} className="mt-2" />
              <p className="mt-1 text-soft">{email.all} sent in total</p>
            </>
          ) : (
            <p className="text-soft">Email is not set up.</p>
          )}
        </Card>
      </div>

      {asking && (
        <Panel center title={`Block ${asking.name}?`} onClose={() => setAsking(null)}>
          <p>They are logged out and their QR form stops taking enquiries. Nothing is deleted, and you can unblock them at any time.</p>
          <div className="mt-5 flex flex-wrap gap-2">
            <Button onClick={() => setBlocked(asking, true)}>Block this business</Button>
            <Button look="line" onClick={() => setAsking(null)}>Cancel</Button>
          </div>
        </Panel>
      )}
    </>
  )
}
