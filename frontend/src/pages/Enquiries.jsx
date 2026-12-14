import { Plus, Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { rupees, shortDate } from '../api'
import LeadForm from '../LeadForm'
import LeadPanel from '../LeadPanel'
import { Button, Loading, PageTitle, Panel, Priority, Problem, reasonText, ScoreLine, Status, useApp, useLoad } from '../ui'

export default function Enquiries() {
  const { options } = useApp()
  const [params, setParams] = useSearchParams()
  const { data, error, reload } = useLoad(`/leads?${params}`)
  const [search, setSearch] = useState(params.get('q') ?? '')
  const [openId, setOpenId] = useState(null)
  const [adding, setAdding] = useState(false)

  const change = (values) =>
    setParams(
      (old) => {
        const next = new URLSearchParams(old)
        next.delete('page')
        for (const [key, value] of Object.entries(values)) value ? next.set(key, value) : next.delete(key)
        return next
      },
      { replace: true },
    )

  // Wait until typing stops before searching.
  useEffect(() => {
    if (search === (params.get('q') ?? '')) return
    const timer = setTimeout(() => change({ q: search }), 300)
    return () => clearTimeout(timer)
  })

  const filter = (key, label, list) => (
    <select aria-label={label} className="input w-auto max-sm:w-[calc(50%-0.25rem)]" value={params.get(key) ?? ''} onChange={(e) => change({ [key]: e.target.value })}>
      <option value="">{label}</option>
      {list.map(([value, text]) => (
        <option key={value} value={value}>{text}</option>
      ))}
    </select>
  )
  const same = (list) => list.map((x) => [x, x])
  const filtered = [...params.keys()].some((k) => k !== 'sort' && k !== 'page')

  return (
    <>
      <PageTitle title="Enquiries" text="Open a customer to see the next step and write a message.">
        <Button onClick={() => setAdding(true)}>
          <Plus size={18} /> Add enquiry
        </Button>
      </PageTitle>

      <div className="mb-4 flex flex-wrap gap-2">
        <label className="relative w-full sm:w-72">
          <span className="sr-only">Search</span>
          <Search size={18} className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-soft" />
          <input type="search" className="input pl-10" placeholder="Name, phone, product or city" value={search} onChange={(e) => setSearch(e.target.value)} />
        </label>
        {filter('status', 'Any status', [['open', 'Open'], ['lost', 'Lost'], ['recovered', 'Recovered'], ...same(options.statuses)])}
        {filter('priority', 'Any priority', same(['High', 'Medium', 'Low']))}
        {filter('source', 'Any source', same(options.sources))}
        {filter('reason', 'Any reason', same(options.reasons))}
        {filter('due', 'All follow-ups', [['1', 'Follow-up pending']])}
        <select aria-label="Sort" className="input w-auto max-sm:w-full" value={params.get('sort') ?? 'score'} onChange={(e) => change({ sort: e.target.value === 'score' ? '' : e.target.value })}>
          <option value="score">Highest recovery score</option>
          <option value="chance">Highest chance to buy</option>
          <option value="newest">Newest first</option>
        </select>
        {filtered && (
          <Button
            look="plain"
            onClick={() => {
              setSearch('')
              setParams({}, { replace: true })
            }}
          >
            Clear filters
          </Button>
        )}
      </div>

      <Problem>{error}</Problem>
      {!data && !error && <Loading />}
      {data && (
        <>
          <p className="mb-2 text-soft">{data.total} {data.total === 1 ? 'enquiry' : 'enquiries'}</p>
          {data.items.length === 0 ? (
            <p className="rounded-xl border border-line bg-paper px-6 py-14 text-center text-soft">
              {filtered ? 'No enquiries match these filters.' : 'No enquiries yet. Add your first one.'}
            </p>
          ) : (
            <div className="overflow-hidden rounded-xl border border-line bg-paper">
              <table className="w-full text-left">
                <thead className="border-b border-line text-sm text-soft max-md:hidden">
                  <tr>
                    {['Customer', 'Product', 'Status', 'Best next step', 'Chance to buy', 'Recovery score'].map((h) => (
                      <th key={h} className="px-4 py-3 font-medium last:text-right">{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {data.items.map((lead) => (
                    <tr key={lead.id} onClick={() => setOpenId(lead.id)} className="cursor-pointer hover:bg-sand/50 max-md:grid max-md:grid-cols-[1fr_auto] max-md:gap-x-3 max-md:px-4 max-md:py-3">
                      <td className="md:px-4 md:py-3">
                        <button type="button" className="text-left font-medium" onClick={(e) => { e.stopPropagation(); setOpenId(lead.id) }}>
                          {lead.name}
                        </button>
                        <p className="text-sm text-soft">{lead.source}, {shortDate(lead.enquiry_date)}</p>
                      </td>
                      <td className="max-md:order-3 md:px-4 md:py-3">
                        {lead.product_name}
                        {lead.other_products && <p className="text-sm text-soft">Earlier: {lead.other_products.split('\n').join(', ')}</p>}
                        <p className="text-sm text-soft">{lead.budget ? `Budget ${rupees(lead.budget)}` : ''}</p>
                      </td>
                      <td className="max-md:order-4 max-md:text-right md:px-4 md:py-3">
                        <Status status={lead.status} recovered={lead.recovered} />
                        <p className="text-sm text-soft">{lead.status !== 'Purchased' && lead.reason !== lead.status && reasonText(lead)}</p>
                      </td>
                      <td className="max-md:hidden md:px-4 md:py-3">{lead.status === 'Purchased' ? <span className="text-soft">Done</span> : lead.action.title}</td>
                      <td className="tabular-nums max-md:hidden md:px-4 md:py-3">{lead.chance ? `${lead.chance.percent}%` : ''}</td>
                      <td className="max-md:order-2 md:px-4 md:py-3">
                        {lead.recovery && (
                          <span className="flex items-center justify-end gap-3">
                            <ScoreLine value={lead.recovery.score} className="w-16 max-lg:hidden" />
                            <span className="font-medium tabular-nums">{lead.recovery.score}</span>
                            <Priority level={lead.recovery.priority} />
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {data.pages > 1 && (
            <div className="mt-4 flex items-center justify-center gap-4">
              <Button look="line" disabled={data.page <= 1} onClick={() => change({ page: String(data.page - 1) })}>Previous</Button>
              <span className="text-soft">Page {data.page} of {data.pages}</span>
              <Button look="line" disabled={data.page >= data.pages} onClick={() => change({ page: String(data.page + 1) })}>Next</Button>
            </div>
          )}
        </>
      )}

      {adding && (
        <Panel title="Add enquiry" onClose={() => setAdding(false)}>
          <LeadForm
            onCancel={() => setAdding(false)}
            onSaved={(lead) => {
              setAdding(false)
              setOpenId(lead.id)
              reload()
            }}
          />
        </Panel>
      )}
      {openId && (
        <LeadPanel
          key={openId}
          id={openId}
          onClose={() => {
            setOpenId(null)
            reload()
          }}
        />
      )}
    </>
  )
}
