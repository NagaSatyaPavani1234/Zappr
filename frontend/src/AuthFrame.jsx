import { Copy } from 'lucide-react'
import { useState } from 'react'
import { Wordmark, ZMark } from './Logo'
import { Button } from './ui'

/** The logo on one side, the form on the other. */
export default function AuthFrame({ children }) {
  return (
    <main className="grid min-h-dvh lg:grid-cols-2">
      <div className="flex flex-col items-center justify-center bg-sand/50 px-6 py-10 text-center">
        <ZMark className="h-28 sm:h-36 lg:h-56" weight={5} draw />
        <Wordmark className="mt-6 text-3xl lg:mt-10 lg:text-5xl" />
        <p className="mt-5 max-w-sm text-soft lg:text-lg">Know who to call back, what to offer them, and what to say.</p>
        <p className="mt-3 max-w-sm text-soft max-lg:hidden">For boutiques, jewellers, salons, electronics, furniture, cosmetics, footwear and any other small business.</p>
      </div>

      <div className="flex items-center justify-center px-6 py-10">
        <div className="w-full max-w-md">{children}</div>
      </div>
    </main>
  )
}

/** Shown once. Zappr keeps only a scrambled copy, so it cannot be shown again. */
export function RecoveryCode({ code, onDone, done = 'I saved it, continue' }) {
  const [copied, setCopied] = useState(false)
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(code)
      setCopied(true)
    } catch {
      /* the code is shown, so it can be written down */
    }
  }
  return (
    <div className="space-y-4">
      <p>If you forget your password, this code lets you set a new one. Write it down or take a photo now, because it is shown only once.</p>
      <p className="rounded-lg border border-gold bg-sand px-4 py-4 text-center text-2xl font-medium tracking-wider text-maroon select-all">{code}</p>
      <div className="flex flex-wrap gap-2">
        <Button onClick={onDone}>{done}</Button>
        <Button look="line" onClick={copy}><Copy size={16} /> {copied ? 'Copied' : 'Copy'}</Button>
      </div>
    </div>
  )
}
