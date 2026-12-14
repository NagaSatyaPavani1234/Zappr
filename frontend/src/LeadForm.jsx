import { useState } from 'react'
import { api, rupees, showPhone, today } from './api'
import { Questions } from './CustomForm'
import { Button, Check, Field, Problem, useApp, useLoad } from './ui'

const BLANK = {
  name: '', phone: '', email: '', city: '', language: 'English', product_name: '', product_price: '', budget: '', needed_by: '', interest: 'Medium',
  source: 'WhatsApp', enquiry_date: '', status: 'New', reason: '', discount_requested: false, delivery_required: false, notes: '',
}

/** Add a new enquiry, or edit one when `lead` is given. `start` fills in details read from a message. */
export default function LeadForm({ lead, start, onSaved, onCancel }) {
  const { me, options } = useApp()
  const products = useLoad('/products')
  const [form, setForm] = useState(() => {
    const given = lead ?? start ?? {}
    const filled = { ...BLANK, enquiry_date: today() }
    for (const key of Object.keys(BLANK)) if (given[key] != null && given[key] !== '') filled[key] = given[key]
    if (filled.phone) filled.phone = showPhone(filled.phone)
    return filled
  })
  const [answers, setAnswers] = useState(() => Object.fromEntries(((lead ?? start)?.answers ?? []).map((a) => [a.id, a.value])))
  const [error, setError] = useState('')
  const [duplicate, setDuplicate] = useState(null)
  const [busy, setBusy] = useState(false)

  const set = (key) => (e) => {
    const value = e.target.type === 'checkbox' ? e.target.checked : e.target.value
    setForm((f) => {
      const next = { ...f, [key]: value }
      if (key === 'product_name') {
        const found = products.data?.find((p) => p.name.toLowerCase() === value.trim().toLowerCase())
        if (found) next.product_price = found.price
      }
      return next
    })
  }

  const save = async (merge = false) => {
    setBusy(true)
    setError('')
    setDuplicate(null)
    const body = { ...form, product_price: form.product_price ? Number(form.product_price) : null, budget: form.budget ? Number(form.budget) : null, needed_by: form.needed_by || null, answers }
    try {
      onSaved(
        lead
          ? await api(`/leads/${lead.id}`, { method: 'PATCH', body })
          : await api(`/leads${merge ? '?merge=true' : ''}`, { method: 'POST', body }),
      )
    } catch (e) {
      if (e.status === 409 && !lead) setDuplicate(e.message)
      else setError(e.message)
      setBusy(false)
    }
  }

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault()
        save()
      }}
      className="grid gap-4 sm:grid-cols-2"
    >
      <Field label="Customer name" value={form.name} onChange={set('name')} required maxLength={100} />
      <Field label="Phone" value={form.phone} onChange={set('phone')} type="tel" inputMode="tel" maxLength={25} placeholder="10-digit number" />
      <Field label="Email (optional)" value={form.email} onChange={set('email')} type="email" maxLength={200} placeholder="ravi@example.com" />
      <Field label="Product or service" value={form.product_name} onChange={set('product_name')} list="product-names" maxLength={160} />
      <datalist id="product-names">
        {products.data?.map((p) => <option key={p.id} value={p.name}>{rupees(p.price)}</option>)}
      </datalist>
      <Field label="Price told to them (₹)" value={form.product_price} onChange={set('product_price')} type="number" min="1" inputMode="numeric" />
      <Field label="Their budget (₹)" value={form.budget} onChange={set('budget')} type="number" min="1" inputMode="numeric" />
      <Field label={me.category === 'Salon' ? 'Date they want' : 'Needed by'} value={form.needed_by} onChange={set('needed_by')} type="date" />
      <Questions fields={me.fields} required={false} choose="Not told" props={(f) => ({ value: answers[f.id] ?? '', onChange: (e) => setAnswers((a) => ({ ...a, [f.id]: e.target.value })) })} />
      <Field label="Interest" value={form.interest} onChange={set('interest')} options={options.interests} />
      <Field label="Where they came from" value={form.source} onChange={set('source')} options={options.sources} />
      <Field label="Enquiry date" value={form.enquiry_date} onChange={set('enquiry_date')} type="date" max={today()} required />
      <Field label="Status" value={form.status} onChange={set('status')} options={options.statuses} />
      <Field label="Why they have not bought" value={form.reason} onChange={set('reason')} options={[['', lead?.guess ? `${lead.guess.reason} (guessed)` : 'Not asked yet'], ...options.reasons]} />
      <Field label="City" value={form.city} onChange={set('city')} maxLength={60} />
      <Field label="Language for messages" value={form.language} onChange={set('language')} options={options.languages} />
      <Check label="Asked for a discount" checked={form.discount_requested} onChange={set('discount_requested')} />
      <Check label="Needs delivery" checked={form.delivery_required} onChange={set('delivery_required')} />
      <Field label="Notes" value={form.notes} onChange={set('notes')} rows={3} maxLength={2000} className="sm:col-span-2" />

      <div className="space-y-3 sm:col-span-2">
        <Problem>{error}</Problem>
        {duplicate && (
          <div role="alert" className="rounded-lg border border-gold bg-sand px-4 py-3">
            <p className="font-medium">{duplicate}</p>
            <p>Add this as another enquiry from the same customer?</p>
            <div className="mt-3 flex flex-wrap gap-2">
              <Button busy={busy} onClick={() => save(true)}>Add to same customer</Button>
              <Button look="line" onClick={() => setDuplicate(null)}>Change the number</Button>
            </div>
          </div>
        )}
        {!duplicate && (
          <div className="flex gap-2">
            <Button type="submit" busy={busy}>{busy ? 'Saving...' : lead ? 'Save changes' : 'Save enquiry'}</Button>
            <Button look="line" onClick={onCancel}>Cancel</Button>
          </div>
        )}
      </div>
    </form>
  )
}
