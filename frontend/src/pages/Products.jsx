import { Pencil, Plus } from 'lucide-react'
import { useState } from 'react'
import { api, rupees } from '../api'
import { Button, Check, Field, Loading, PageTitle, Panel, Problem, itemWords, useApp, useLoad } from '../ui'

export default function Products() {
  const { me } = useApp()
  const words = itemWords(me.category)
  const stock = me.fields.find((f) => f.stock)
  const { data, error, reload } = useLoad('/products')
  const [editing, setEditing] = useState(null)
  const [problem, setProblem] = useState('')

  const toggleStock = async (product) => {
    setProblem('')
    try {
      await api(`/products/${product.id}`, { method: 'PUT', body: { ...product, in_stock: !product.in_stock } })
      reload()
    } catch (e) {
      setProblem(e.message)
    }
  }

  return (
    <>
      <PageTitle title={words.many} text={`Zappr uses this list to suggest something that fits a customer's budget, or to replace a ${words.one} that is not available.`}>
        <Button onClick={() => setEditing({})}><Plus size={18} /> Add {words.one}</Button>
      </PageTitle>
      <Problem>{error || problem}</Problem>
      {!data && !error && <Loading />}
      {data?.length === 0 && <p className="rounded-xl border border-line bg-paper px-6 py-14 text-center text-soft">Nothing here yet. Add a few so Zappr can suggest alternatives.</p>}
      {data?.length > 0 && (
        <ul className="divide-y divide-line rounded-xl border border-line bg-paper">
          {data.map((p) => (
            <li key={p.id} className="grid grid-cols-[1fr_auto] items-center gap-x-6 gap-y-1 px-5 py-3 md:grid-cols-[2fr_1fr_6rem_9rem_auto]">
              <span>
                <span className={`font-medium ${p.in_stock ? '' : 'text-soft'}`}>{p.name}</span>
                <span className="block text-sm text-soft">{p.details}</span>
                {stock && p.variants && <span className="block text-sm text-soft">{stock.label} in stock: {p.variants}</span>}
              </span>
              <span className="text-soft max-md:hidden">{p.category}</span>
              <span className="text-right font-medium tabular-nums">{rupees(p.price)}</span>
              <Check label={p.in_stock ? words.yes : words.no} aria-label={`${p.name}: ${words.yes}`} checked={p.in_stock} onChange={() => toggleStock(p)} />
              <button type="button" onClick={() => setEditing(p)} aria-label={`Edit ${p.name}`} className="grid size-11 place-items-center justify-self-end rounded-full text-maroon hover:bg-sand">
                <Pencil size={17} />
              </button>
            </li>
          ))}
        </ul>
      )}
      {editing && (
        <ProductForm
          product={editing}
          words={words}
          stock={stock}
          categories={[...new Set(data?.map((p) => p.category).filter(Boolean))]}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null)
            reload()
          }}
        />
      )}
    </>
  )
}

function ProductForm({ product, words, stock, categories, onClose, onSaved }) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const run = async (task) => {
    setBusy(true)
    setError('')
    try {
      await task()
      onSaved()
    } catch (e) {
      setError(e.message)
      setBusy(false)
    }
  }
  const submit = (event) => {
    event.preventDefault()
    const f = Object.fromEntries(new FormData(event.currentTarget))
    const body = { variants: product.variants, ...f, price: Number(f.price), delivery_days: Number(f.delivery_days), in_stock: f.in_stock === 'on' }
    run(() => api(product.id ? `/products/${product.id}` : '/products', { method: product.id ? 'PUT' : 'POST', body }))
  }
  return (
    <Panel center title={`${product.id ? 'Edit' : 'Add'} ${words.one}`} onClose={onClose}>
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <Field label={words.one === 'service' ? 'Service name' : 'Product name'} name="name" defaultValue={product.name} required minLength={2} maxLength={120} className="sm:col-span-2" />
        <Field label="Type" name="category" defaultValue={product.category} maxLength={60} list="product-types" hint="Alternatives come from the same type" />
        <datalist id="product-types">{categories.map((c) => <option key={c} value={c} />)}</datalist>
        <Field label="Price (₹)" name="price" type="number" min="1" inputMode="numeric" defaultValue={product.price} required />
        <Field label={words.one === 'service' ? 'Days to wait for a booking' : 'Delivery time (days)'} name="delivery_days" type="number" min="0" max="90" defaultValue={product.delivery_days ?? (words.one === 'service' ? 0 : 3)} required />
        <div className="self-end"><Check label={words.yes} name="in_stock" defaultChecked={product.in_stock ?? true} /></div>
        {stock && (
          <Field label={`${stock.label} in stock`} name="variants" defaultValue={product.variants} maxLength={300} className="sm:col-span-2" placeholder={stock.options.slice(1, 4).join(', ')} hint="Put a comma between them. Leave empty if you do not want Zappr to check this." />
        )}
        <Field label="Details" name="details" defaultValue={product.details} maxLength={300} className="sm:col-span-2" placeholder={words.details} />
        <div className="space-y-3 sm:col-span-2">
          <Problem>{error}</Problem>
          <div className="flex flex-wrap gap-2">
            <Button type="submit" busy={busy}>Save {words.one}</Button>
            {product.id && <Button look="plain" busy={busy} onClick={() => run(() => api(`/products/${product.id}`, { method: 'DELETE' }))}>Delete</Button>}
          </div>
        </div>
      </form>
    </Panel>
  )
}
