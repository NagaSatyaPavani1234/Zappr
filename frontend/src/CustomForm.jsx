import { Plus, X } from 'lucide-react'
import { Button, Check, Field } from './ui'

// Our suggested questions, for the customer form in other languages. The shop's own words are shown as typed.
const WORDS = {
  Telugu: {
    Size: 'సైజ్', Colour: 'రంగు', Metal: 'మెటల్', Occasion: 'సందర్భం', Storage: 'స్టోరేజ్', 'Brand or model': 'బ్రాండ్ లేదా మోడల్', Material: 'మెటీరియల్', Shade: 'షేడ్',
    'Skin type': 'చర్మ రకం', 'Preferred time': 'మీకు వీలైన సమయం', Morning: 'ఉదయం', Afternoon: 'మధ్యాహ్నం', Evening: 'సాయంత్రం', Wedding: 'పెళ్లి', Festival: 'పండుగ',
    Gift: 'గిఫ్ట్', 'Daily wear': 'రోజూ వేసుకోవడానికి', Gold: 'బంగారం', Silver: 'వెండి',
  },
  Hindi: {
    Size: 'साइज़', Colour: 'रंग', Metal: 'मेटल', Occasion: 'मौका', Storage: 'स्टोरेज', 'Brand or model': 'ब्रांड या मॉडल', Material: 'मटीरियल', Shade: 'शेड',
    'Skin type': 'त्वचा का प्रकार', 'Preferred time': 'पसंदीदा समय', Morning: 'सुबह', Afternoon: 'दोपहर', Evening: 'शाम', Wedding: 'शादी', Festival: 'त्योहार',
    Gift: 'गिफ़्ट', 'Daily wear': 'रोज़ पहनने के लिए', Gold: 'सोना', Silver: 'चाँदी',
  },
}
const TYPES = [['text', 'Short text'], ['choice', 'Choose from a list'], ['number', 'Number'], ['date', 'Date']]
const ALWAYS = 'Name, WhatsApp number, product, budget, needed-by date, interest, email, city, delivery and a message'
export const MOST = 10

/** The shop's own questions, filled in by the customer or by the owner. `props(field)` connects each one to its form. */
export function Questions({ fields, props, language = 'English', choose = 'Choose one', required = true }) {
  const say = (text) => WORDS[language]?.[text] ?? text
  return fields.map((f) => {
    const own = props(f)
    const known = own.value && !f.options.includes(own.value) ? [own.value] : []
    return (
      <Field
        key={f.id}
        label={say(f.label) + (required && f.required ? ' *' : '')}
        required={required && f.required}
        maxLength={100}
        {...(f.type === 'choice' ? { options: [['', choose], ...[...known, ...f.options].map((o) => [o, say(o)])], maxLength: undefined } : {})}
        {...(f.type === 'number' ? { type: 'number', step: 'any', inputMode: 'decimal' } : f.type === 'date' ? { type: 'date' } : {})}
        {...own}
      />
    )
  })
}

/** Questions from the backend -> what the editor works with, and back. */
export const forEditing = (fields) => fields.map((f) => ({ ...f, key: f.id, choices: f.options.join(', ') }))
export const forSaving = (fields) =>
  fields.map(({ id, label, type, required, say, stock, choices }) => ({
    id, label, type, required, say, stock, options: type === 'choice' ? choices.split(',').map((o) => o.trim()).filter(Boolean) : [],
  }))

/** The owner decides what else customers are asked. */
export function FormEditor({ fields, onChange }) {
  const set = (key, changes) =>
    onChange(fields.map((f) => (f.key === key ? { ...f, ...changes } : changes.stock ? { ...f, stock: false } : f)))
  const add = () =>
    onChange([...fields, { key: crypto.randomUUID?.() ?? String(Math.random()), id: '', label: '', type: 'text', choices: '', required: false, say: true, stock: false }])
  return (
    <div className="space-y-4">
      <p className="text-soft">Every form asks: {ALWAYS}.</p>
      <p className="font-medium">Extra questions for your customers</p>
      {fields.length === 0 && <p className="text-soft">None yet.</p>}
      <ul className="space-y-3">
        {fields.map((f) => (
          <li key={f.key} className="relative grid gap-x-4 gap-y-3 rounded-lg border border-line bg-cream/60 p-4 pr-12 sm:grid-cols-2">
            <Field label="Question" value={f.label} onChange={(e) => set(f.key, { label: e.target.value })} required maxLength={40} placeholder="Sleeve length" />
            <Field label="Answer type" value={f.type} onChange={(e) => set(f.key, { type: e.target.value, ...(['number', 'date'].includes(e.target.value) && { stock: false }) })} options={TYPES} />
            {f.type === 'choice' && (
              <Field label="Choices" value={f.choices} onChange={(e) => set(f.key, { choices: e.target.value })} required maxLength={1000} placeholder="Short, Elbow, Full" hint="Put a comma between them" className="sm:col-span-2" />
            )}
            <div className="sm:col-span-2">
              <Check label="Customer must answer this" checked={f.required} onChange={(e) => set(f.key, { required: e.target.checked })} />
              <Check label="Mention the answer in follow-up messages" checked={f.say} onChange={(e) => set(f.key, { say: e.target.checked })} />
              {['text', 'choice'].includes(f.type) && (
                <Check label="Check the answer against the stock in my products" checked={f.stock} onChange={(e) => set(f.key, { stock: e.target.checked })} />
              )}
            </div>
            <button type="button" onClick={() => onChange(fields.filter((x) => x.key !== f.key))} aria-label={`Remove ${f.label || 'this question'}`} className="absolute top-1 right-1 grid size-11 place-items-center rounded-full text-maroon hover:bg-sand">
              <X size={18} />
            </button>
          </li>
        ))}
      </ul>
      {fields.length < MOST && (
        <Button look="line" onClick={add}><Plus size={16} /> Add a question</Button>
      )}
    </div>
  )
}
