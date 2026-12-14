import { X } from 'lucide-react'
import { createContext, useCallback, useContext, useEffect, useId, useRef, useState } from 'react'
import { api } from './api'

const LOOKS = {
  main: 'bg-maroon text-cream hover:bg-wine',
  gold: 'bg-gold-light text-ink hover:bg-gold',
  line: 'border border-gold/70 bg-paper text-maroon hover:bg-sand',
  plain: 'text-maroon hover:bg-sand',
}

export function Button({ look = 'main', className = '', busy, children, ...props }) {
  return (
    <button
      type="button"
      {...props}
      disabled={busy || props.disabled}
      className={`inline-flex min-h-11 items-center justify-center gap-2 rounded-full px-5 font-medium whitespace-nowrap transition-colors disabled:opacity-50 ${LOOKS[look]} ${className}`}
    >
      {children}
    </button>
  )
}

export function Card({ title, action, children, className = '' }) {
  return (
    <section className={`rounded-xl border border-line bg-paper p-5 sm:p-6 ${className}`}>
      {title && (
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg">{title}</h2>
          {action}
        </div>
      )}
      {children}
    </section>
  )
}

export function PageTitle({ title, text, children }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="text-3xl">{title}</h1>
        {text && <p className="mt-1 max-w-2xl text-soft">{text}</p>}
      </div>
      <div className="flex flex-wrap gap-2">{children}</div>
    </div>
  )
}

/** Label + input. Pass `options` for a dropdown or `rows` for a text box. */
export function Field({ label, hint, options, rows, className = '', ...props }) {
  const id = useId()
  return (
    <div className={className}>
      <label htmlFor={id} className="mb-1 block text-sm font-medium">
        {label}
      </label>
      {options ? (
        <select id={id} className="input" {...props}>
          {options.map((o) => {
            const [value, text] = Array.isArray(o) ? o : [o, o]
            return (
              <option key={value} value={value}>
                {text}
              </option>
            )
          })}
        </select>
      ) : rows ? (
        <textarea id={id} rows={rows} className="input" {...props} />
      ) : (
        <input id={id} className="input" {...props} />
      )}
      {hint && <p className="mt-1 text-sm text-soft">{hint}</p>}
    </div>
  )
}

export function Check({ label, ...props }) {
  return (
    <label className="flex min-h-11 items-center gap-3">
      <input type="checkbox" className="size-5 shrink-0" {...props} />
      <span>{label}</span>
    </label>
  )
}

const PRIORITY = {
  High: 'bg-maroon text-cream',
  Medium: 'bg-gold-light/60 text-ink',
  Low: 'border border-line text-soft',
}
export function Priority({ level }) {
  return <span className={`inline-block rounded-full px-2.5 py-0.5 text-sm font-medium ${PRIORITY[level]}`}>{level}</span>
}

const STATUS_DOT = {
  New: 'bg-gold-light',
  Contacted: 'bg-gold',
  Responded: 'bg-bronze',
  Pending: 'border-2 border-gold',
  Purchased: 'bg-maroon',
  'Not interested': 'border-2 border-soft',
}
export function Status({ status, recovered }) {
  return (
    <span className="inline-flex items-center gap-2 whitespace-nowrap">
      <span className={`size-2.5 rounded-full ${STATUS_DOT[status]}`} />
      {recovered ? 'Recovered' : status}
    </span>
  )
}

/** A thin gold line that ends in a dot, like the tail of the Z in our logo. */
export function ScoreLine({ value, max = 100, className = '' }) {
  const percent = Math.max(0, Math.min(100, (value / max) * 100))
  return (
    <div className={`relative h-3 ${className}`} aria-hidden="true">
      <div className="absolute inset-x-0 top-1/2 h-px bg-line" />
      <div className="absolute inset-y-0 left-0" style={{ width: `calc(${percent}% * 0.97 + 3%)` }}>
        <div className="absolute inset-x-0 top-1/2 h-0.5 -translate-y-1/2 rounded-full bg-gold" />
        <div className="absolute top-1/2 right-0 size-2.5 -translate-y-1/2 rounded-full bg-gold" />
      </div>
    </div>
  )
}

/** A panel from the right side (default) or a box in the middle. Uses the browser's own dialog. */
export function Panel({ title, onClose, children, center = false }) {
  const ref = useRef(null)
  useEffect(() => {
    const dialog = ref.current
    if (!dialog.open) dialog.showModal()
    document.body.style.overflow = 'hidden'
    return () => {
      document.body.style.overflow = ''
    }
  }, [])
  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={(e) => {
        if (e.target !== ref.current) return
        e.preventDefault()
        onClose()
      }}
      onMouseDown={(e) => e.target === ref.current && onClose()}
      className={
        center
          ? 'fixed inset-0 m-auto h-fit max-h-[92dvh] w-[min(40rem,94vw)] overflow-y-auto overscroll-contain rounded-xl bg-cream'
          : 'slide-in fixed inset-y-0 right-0 left-auto h-dvh w-full max-w-2xl overflow-y-auto overscroll-contain bg-cream'
      }
    >
      <div className="sticky top-0 z-10 flex items-center justify-between gap-4 border-b border-line bg-cream px-5 py-3 sm:px-6">
        <h2 className="truncate text-xl">{title}</h2>
        <button type="button" onClick={onClose} aria-label="Close" className="-mr-2 grid size-11 place-items-center rounded-full hover:bg-sand">
          <X size={20} />
        </button>
      </div>
      <div className="p-5 sm:p-6">{children}</div>
    </dialog>
  )
}

export function Problem({ children }) {
  return children ? (
    <p role="alert" className="rounded-lg border border-maroon/30 bg-blush px-4 py-3 text-maroon">
      {children}
    </p>
  ) : null
}

export const Loading = () => <p className="py-16 text-center text-soft">Loading...</p>

/** Load something from the backend: { data, error, reload, setData } */
export function useLoad(path) {
  const [state, setState] = useState({ data: null, error: '' })
  const latest = useRef(0)
  const reload = useCallback(() => {
    const call = ++latest.current
    return api(path)
      .then((data) => call === latest.current && setState({ data, error: '' }))
      .catch((e) => call === latest.current && setState((s) => ({ ...s, error: e.message })))
  }, [path])
  useEffect(() => {
    reload()
  }, [reload])
  return { ...state, reload, setData: (data) => setState({ data, error: '' }) }
}

/** The recorded reason for not buying, our guess, or neither. */
export const reasonText = (lead) => lead.reason || (lead.guess ? `${lead.guess.reason} (guessed)` : 'Reason not asked yet')

/** A salon has services, every other shop has products. */
export function itemWords(category) {
  return category === 'Salon'
    ? { one: 'service', many: 'Services', yes: 'Available', no: 'Not available', details: 'Time, what is included' }
    : { one: 'product', many: 'Products', yes: 'In stock', no: 'Out of stock', details: 'Material, sizes, warranty' }
}

/** The signed-in business and the fixed lists (statuses, reasons, ...). */
export const AppContext = createContext(null)
export const useApp = () => useContext(AppContext)
