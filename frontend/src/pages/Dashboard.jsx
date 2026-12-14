import { Sparkles } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, LabelList, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { rupees, shortDate } from '../api'
import LeadPanel from '../LeadPanel'
import { Card, Loading, PageTitle, Priority, Problem, ScoreLine, useApp, useLoad } from '../ui'

const MAROON = '#7F2A2A'
const GOLD = '#C9A063'
const AXIS = { tick: { fill: '#7D5A55', fontSize: 13 }, tickLine: false, axisLine: false }
const TIP = {
  contentStyle: { background: '#FFFDFA', border: '1px solid #EADFCD', borderRadius: 8, color: '#3F1B19' },
  itemStyle: { color: '#3F1B19' },
  cursor: { fill: '#F5ECDC', stroke: '#EADFCD' },
}

function Number({ label, value, note, to }) {
  return (
    <Link to={to} className="group rounded-lg px-1 py-2">
      <p className="font-brand text-4xl text-maroon tabular-nums">{value}</p>
      <p className="mt-1 font-medium underline-offset-4 group-hover:underline">{label}</p>
      <p className="text-sm text-soft">{note}</p>
    </Link>
  )
}

/** One-colour horizontal bars with the number written at the end. */
function Bars({ data, dataKey, unit = '', label }) {
  return (
    <div role="img" aria-label={`${label}: ${data.map((d) => `${d.name} ${d[dataKey]}${unit}`).join(', ')}`}>
      <ResponsiveContainer width="100%" height={data.length * 40 + 8}>
        <BarChart data={data} layout="vertical" margin={{ left: 0, right: 48, top: 0, bottom: 0 }} barSize={14}>
          <XAxis type="number" hide domain={[0, 'dataMax']} />
          <YAxis type="category" dataKey="name" width={148} {...AXIS} />
          <Tooltip
            {...TIP}
            formatter={(value, _, { payload }) => [unit === '%' ? `${payload.bought} of ${payload.total} bought` : value, label]}
          />
          <Bar dataKey={dataKey} fill={MAROON} radius={[0, 4, 4, 0]} isAnimationActive={false}>
            <LabelList dataKey={dataKey} position="right" formatter={(v) => `${v}${unit}`} fill="#3F1B19" fontSize={13} />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

export default function Dashboard() {
  const { me } = useApp()
  const { data, error, reload } = useLoad('/dashboard')
  const [openId, setOpenId] = useState(null)
  if (error) return <Problem>{error}</Problem>
  if (!data) return <Loading />

  const t = data.totals
  if (!t.enquiries)
    return (
      <div className="mx-auto max-w-md py-16 text-center">
        <h1 className="text-3xl">Add your first customer</h1>
        <p className="mt-2 text-soft">Paste a WhatsApp message, upload a CSV, or print a QR code for your shop.</p>
        <Link to="/capture" className="mt-6 inline-flex min-h-11 items-center rounded-full bg-maroon px-6 font-medium text-cream hover:bg-wine">
          Add customers
        </Link>
      </div>
    )

  return (
    <>
      <PageTitle title={me.owner_name ? `Namaste, ${me.owner_name}` : me.name} text={data.insight}>
        <Link to="/follow-ups" className="inline-flex min-h-11 items-center gap-2 rounded-full bg-maroon px-5 font-medium text-cream hover:bg-wine">
          <Sparkles size={16} /> Write all follow-ups
        </Link>
      </PageTitle>

      <Card>
        <div className="grid grid-cols-2 gap-x-6 gap-y-5 md:grid-cols-4">
          <Number label="Total enquiries" value={t.enquiries} note={`${t.conversion}% purchased`} to="/enquiries?sort=newest" />
          <Number label="Converted" value={t.converted} note="Purchased" to="/enquiries?status=Purchased" />
          <Number label="Lost" value={t.lost} note="Did not buy, reason known" to="/enquiries?status=lost" />
          <Number label="Recovered" value={t.recovered} note={`Sales worth ${rupees(t.recovered_value)}`} to="/enquiries?status=recovered" />
          <Number label="Pending follow-ups" value={t.pending} note="Waiting for your message" to="/follow-ups" />
          <Number label="High priority" value={t.high_priority} note="Contact these first" to="/enquiries?priority=High" />
          <Number label="Recovery attempts" value={t.attempts} note="Follow-ups after a lost sale" to="/enquiries?status=lost" />
        </div>
      </Card>

      <div className="mt-6 grid gap-6 lg:grid-cols-5">
        <Card
          title="Contact these customers first"
          className="lg:col-span-3"
          action={
            <Link to="/follow-ups" className="flex min-h-11 items-center text-maroon underline decoration-gold underline-offset-4">
              Write all messages
            </Link>
          }
        >
          {data.top.length === 0 && <p className="text-soft">No follow-ups are waiting. Well done!</p>}
          <ul className="-my-2 divide-y divide-line">
            {data.top.map((lead) => (
              <li key={lead.id}>
                <button type="button" onClick={() => setOpenId(lead.id)} className="-mx-2 grid w-[calc(100%+1rem)] grid-cols-[1fr_auto] items-center gap-x-4 rounded-lg px-2 py-3 text-left hover:bg-sand/60 sm:grid-cols-[1fr_7rem_auto]">
                  <span className="min-w-0">
                    <span className="block truncate font-medium">
                      {lead.name} <span className="font-normal text-soft">{lead.product_name}</span>
                    </span>
                    <span className="block truncate text-sm text-soft">{lead.action.title}</span>
                  </span>
                  <ScoreLine value={lead.recovery.score} className="max-sm:hidden" />
                  <span className="flex items-center gap-3">
                    <span className="w-6 text-right font-medium tabular-nums">{lead.recovery.score}</span>
                    <Priority level={lead.recovery.priority} />
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </Card>

        <Card title="Why customers did not buy" className="lg:col-span-2">
          {data.reasons.length ? <Bars data={data.reasons} dataKey="count" label="Customers" /> : <p className="text-soft">No reasons recorded yet.</p>}
        </Card>

        <Card title="Enquiries and purchases in each 7 days" className="lg:col-span-5">
          <div className="mb-2 flex gap-5 text-sm">
            <span className="flex items-center gap-2"><span className="h-0.5 w-5 bg-maroon" />Enquiries</span>
            <span className="flex items-center gap-2"><span className="h-0.5 w-5 bg-gold" />Purchases</span>
          </div>
          <ResponsiveContainer width="100%" height={240}>
            <LineChart data={data.trend} margin={{ left: -20, right: 12, top: 8 }}>
              <CartesianGrid vertical={false} stroke="#EADFCD" />
              <XAxis dataKey="to" tickFormatter={shortDate} {...AXIS} />
              <YAxis allowDecimals={false} {...AXIS} />
              <Tooltip {...TIP} labelFormatter={(_, [point]) => point && `${shortDate(point.payload.from)} to ${shortDate(point.payload.to)}`} />
              <Line name="Enquiries" dataKey="enquiries" stroke={MAROON} strokeWidth={2} dot={{ r: 4, fill: MAROON, stroke: '#FFFDFA', strokeWidth: 2 }} isAnimationActive={false} />
              <Line name="Purchases" dataKey="purchases" stroke={GOLD} strokeWidth={2} dot={{ r: 4, fill: GOLD, stroke: '#FFFDFA', strokeWidth: 2 }} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </Card>

        <Card title="Who buys most, by source" className="lg:col-span-3">
          <Bars data={data.sources} dataKey="rate" unit="%" label="Purchased" />
        </Card>

        <Card title="Winning customers back" className="lg:col-span-2">
          <Bars data={data.funnel} dataKey="count" label="Customers" />
        </Card>
      </div>

      {openId && (
        <LeadPanel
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
