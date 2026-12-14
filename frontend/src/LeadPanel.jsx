import { Minus, Pencil, Plus, Sparkles, Trash2, X } from 'lucide-react'
import { useState } from 'react'
import { api, dateTime, rupees, shortDate, showPhone } from './api'
import LeadForm from './LeadForm'
import MessageBox from './MessageBox'
import { Button, Field, Loading, Panel, Priority, Problem, ScoreLine, Status, useApp, useLoad } from './ui'

/** Everything about one customer: why they matter, what to do, what to say, and what happened. */
export default function LeadPanel({ id, onClose }) {
  const { data: lead, error, setData } = useLoad(`/leads/${id}`)
  const [editing, setEditing] = useState(false)

  return (
    <Panel title={lead?.name ?? 'Customer'} onClose={onClose}>
      <Problem>{error}</Problem>
      {!lead && !error && <Loading />}
      {lead && editing && (
        <LeadForm
          lead={lead}
          onCancel={() => setEditing(false)}
          onSaved={(saved) => {
            setData(saved)
            setEditing(false)
          }}
        />
      )}
      {lead && !editing && <Details lead={lead} setLead={setData} onEdit={() => setEditing(true)} onClose={onClose} />}
    </Panel>
  )
}

function Details({ lead, setLead, onEdit, onClose }) {
  const { options } = useApp()
  const [error, setError] = useState('')
  const [confirmDelete, setConfirmDelete] = useState(false)

  const save = async (changes) => {
    setError('')
    try {
      setLead(await api(`/leads/${lead.id}`, { method: 'PATCH', body: changes }))
    } catch (e) {
      setError(e.message)
    }
  }
  const remove = async () => {
    try {
      await api(`/leads/${lead.id}`, { method: 'DELETE' })
      onClose()
    } catch (e) {
      setError(e.message)
    }
  }

  return (
    <div className="space-y-8">
      <section>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="text-lg">{lead.product_name || 'No product recorded'}</p>
            <p className="text-soft">
              {[lead.product_price && `Price ${rupees(lead.product_price)}`, lead.budget && `Budget ${rupees(lead.budget)}`].filter(Boolean).join(', ')}
            </p>
            {(lead.needed_by || lead.answers.length > 0) && (
              <dl className="mt-2 mb-2 flex flex-wrap gap-2">
                {[...(lead.needed_by ? [{ id: 'needed_by', label: 'Needed by', value: shortDate(lead.needed_by) }] : []), ...lead.answers].map((a) => (
                  <div key={a.id} className="flex gap-1.5 rounded-full bg-sand px-3 py-1">
                    <dt className="text-soft">{a.label}</dt>
                    <dd className="font-medium break-words">{/^\d{4}-\d\d-\d\d$/.test(a.value) ? shortDate(a.value) : a.value}</dd>
                  </div>
                ))}
              </dl>
            )}
            <p className="break-words text-soft">
              {[showPhone(lead.phone) || 'No phone number', lead.email, lead.city, lead.source, shortDate(lead.enquiry_date)].filter(Boolean).join(', ')}
            </p>
            {lead.notes && <p className="mt-2 break-words whitespace-pre-line">{lead.notes}</p>}
          </div>
          <Button look="line" onClick={onEdit}>
            <Pencil size={16} /> Edit
          </Button>
        </div>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <Field label="Status" value={lead.status} options={options.statuses} onChange={(e) => save({ status: e.target.value })} />
          {(lead.status !== 'Purchased' || lead.reason) && (
            <div>
              <Field
                label={lead.status === 'Purchased' ? 'Why they did not buy at first' : 'Why they have not bought'}
                value={lead.reason}
                options={[['', lead.guess ? `${lead.guess.reason} (guessed)` : 'Not asked yet'], ...options.reasons]}
                onChange={(e) => save({ reason: e.target.value })}
              />
              {lead.guess && (
                <div className="mt-1 text-sm text-soft">
                  <p>{lead.guess.why}. Ask them to be sure.</p>
                  <button type="button" onClick={() => save({ reason: lead.guess.reason })} className="min-h-11 text-maroon underline decoration-gold underline-offset-4">Yes, this is the reason</button>
                </div>
              )}
            </div>
          )}
        </div>
        {lead.other_products && (
          <div className="mt-4">
            <p className="text-sm font-medium">Also asked about</p>
            <ul className="mt-1 flex flex-wrap gap-2">
              {lead.other_products.split('\n').map((name) => (
                <li key={name} className="flex items-center rounded-full bg-sand pl-4">
                  {name}
                  <button type="button" onClick={() => save({ done_product: name })} aria-label={`Stop following up on ${name}`} title="They bought it or no longer want it" className="grid size-10 place-items-center rounded-full text-maroon hover:bg-gold-light/50">
                    <X size={16} />
                  </button>
                </li>
              ))}
            </ul>
            <p className="mt-1 text-sm text-soft">The message covers these too. Remove one when they buy it or no longer want it.</p>
          </div>
        )}
        {lead.recovered && <p className="mt-3 rounded-lg bg-sand px-4 py-3 font-medium">You won this customer back.</p>}
        <div className="mt-3">
          <Problem>{error}</Problem>
        </div>
      </section>

      <NextStep key={lead.id} lead={lead} setLead={setLead} />
      {lead.recovery && <Why lead={lead} />}
      <History lead={lead} setLead={setLead} />

      <div className="border-t border-line pt-4">
        {confirmDelete ? (
          <div className="flex flex-wrap items-center gap-3">
            <p>Delete {lead.name} and all history? This cannot be undone.</p>
            <Button onClick={remove}>Delete</Button>
            <Button look="line" onClick={() => setConfirmDelete(false)}>Keep</Button>
          </div>
        ) : (
          <Button look="plain" className="-ml-5" onClick={() => setConfirmDelete(true)}>
            <Trash2 size={16} /> Delete this enquiry
          </Button>
        )}
      </div>
    </div>
  )
}

/** The recommended action, then the message the owner checks and sends on WhatsApp. */
function NextStep({ lead, setLead }) {
  const { options } = useApp()
  const { action, draft } = lead
  const [language, setLanguage] = useState(draft?.language ?? lead.language)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const write = async (inLanguage) => {
    setBusy(true)
    setError('')
    try {
      setLead(await api(`/leads/${lead.id}/message`, { method: 'POST', body: { language: inLanguage } }))
    } catch (e) {
      setError(e.message)
    }
    setBusy(false)
  }

  return (
    <section className="rounded-xl border border-gold/60 bg-paper p-5">
      <p className="text-sm text-soft">Best next step</p>
      <h2 className="text-2xl">{action.title}</h2>
      <p className="mt-1">{action.detail}</p>

      {action.products.length > 0 && (
        <ul className="mt-4 divide-y divide-line border-y border-line">
          {action.products.map((p) => (
            <li key={p.id} className="flex justify-between gap-4 py-2">
              <span>
                {p.name} <span className="text-sm text-soft">{p.details}</span>
              </span>
              <span className="font-medium tabular-nums">{rupees(p.price)}</span>
            </li>
          ))}
        </ul>
      )}

      {action.code !== 'stop' && (
        <div className="mt-5 space-y-4">
          <div className="flex flex-wrap items-center gap-2">
            <div className="flex rounded-full border border-line p-1" role="group" aria-label="Message language">
              {options.languages.map((l) => (
                <button
                  key={l}
                  type="button"
                  disabled={busy}
                  aria-pressed={language === l}
                  onClick={() => {
                    setLanguage(l)
                    if (draft) write(l)
                  }}
                  className={`min-h-9 rounded-full px-3 ${language === l ? 'bg-sand font-medium text-maroon' : 'text-soft hover:text-maroon'}`}
                >
                  {l}
                </button>
              ))}
            </div>
            <Button look={draft ? 'line' : 'main'} busy={busy} onClick={() => write(language)}>
              <Sparkles size={16} /> {busy ? 'Writing...' : draft ? 'Write this one again' : 'Write a message'}
            </Button>
          </div>
          {draft && <MessageBox key={draft.written_at + draft.language} lead={lead} draft={draft} onSent={setLead} />}
          {draft && !lead.phone && <p className="text-sm text-soft">No phone number is saved, so WhatsApp will ask you to choose the contact.</p>}
          <Problem>{error}</Problem>
        </div>
      )}
    </section>
  )
}

function Why({ lead }) {
  const { recovery, chance } = lead
  return (
    <section>
      <div className="flex flex-wrap gap-x-12 gap-y-4">
        <div>
          <h2 className="text-lg">Recovery score</h2>
          <p className="mt-1 flex items-center gap-3">
            <span className="font-brand text-4xl text-maroon">{recovery.score}</span>
            <Priority level={recovery.priority} />
          </p>
        </div>
        {chance && (
          <div>
            <h2 className="text-lg">Chance to buy</h2>
            <p className="mt-1 font-brand text-4xl text-maroon">{chance.percent}%</p>
          </div>
        )}
      </div>
      <ul className="mt-5 space-y-3">
        {recovery.factors.map((f) => (
          <li key={f.name} className="grid grid-cols-[1fr_auto] gap-x-4 sm:grid-cols-[1fr_9rem_4rem] sm:items-center">
            <span>
              {f.name} <span className="block text-sm text-soft">{f.why}</span>
            </span>
            <ScoreLine value={f.points} max={f.max} className="max-sm:order-last max-sm:col-span-2" />
            <span className="text-right tabular-nums">
              {f.points} <span className="text-soft">/ {f.max}</span>
            </span>
          </li>
        ))}
      </ul>
      {chance?.factors.length > 0 && (
        <>
          <p className="mt-6 mb-2 text-sm text-soft">What changes their chance to buy the most</p>
          <ul className="flex flex-wrap gap-2">
            {chance.factors.map((f) => (
              <li key={f.name} className={`flex items-center gap-1.5 rounded-full px-3 py-1 text-sm ${f.helps ? 'bg-sand' : 'bg-blush text-maroon'}`}>
                {f.helps ? <Plus size={14} aria-label="Helps:" /> : <Minus size={14} aria-label="Hurts:" />}
                {f.name}
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}

function History({ lead, setLead }) {
  const [note, setNote] = useState('')
  const [error, setError] = useState('')
  const add = async (event) => {
    event.preventDefault()
    if (!note.trim()) return
    try {
      setLead(await api(`/leads/${lead.id}/note`, { method: 'POST', body: { text: note } }))
      setNote('')
      setError('')
    } catch (e) {
      setError(e.message)
    }
  }
  return (
    <section>
      <h2 className="text-lg">History</h2>
      <form onSubmit={add} className="mt-3 flex items-end gap-2">
        <Field label="Add a note" className="grow" maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Will visit on Sunday" />
        <Button type="submit" look="line" disabled={!note.trim()}>Add</Button>
      </form>
      <Problem>{error}</Problem>
      <ol className="mt-5 ml-1.5 space-y-4 border-l border-gold/60 pl-5">
        {lead.activities.map((a) => (
          <li key={a.id} className="relative">
            <span className="absolute top-1.5 -left-[25px] size-2.5 rounded-full bg-gold" />
            <p className="break-words whitespace-pre-line">{a.kind === 'followup' ? `Follow-up: ${a.text}` : a.kind === 'email' ? `Email sent: ${a.text}` : a.text}</p>
            <p className="text-sm text-soft">{dateTime(a.at)}</p>
          </li>
        ))}
      </ol>
    </section>
  )
}
