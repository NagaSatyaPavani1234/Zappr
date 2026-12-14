import { useId } from 'react'

/** The gold Z from our logo, redrawn as a vector so it stays sharp at any size. */
export function ZMark({ className = 'h-9', weight = 6, draw = false }) {
  const gold = useId()
  return (
    <svg viewBox="410 268 204 246" className={`${className} ${draw ? 'draw' : ''}`} aria-hidden="true">
      <defs>
        <linearGradient id={gold} x1="430" y1="280" x2="590" y2="500" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#E8B96F" />
          <stop offset="0.55" stopColor="#E8C27A" />
          <stop offset="1" stopColor="#C08A55" />
        </linearGradient>
      </defs>
      <path
        pathLength="1"
        d="M429 331C427 343 420 341 421 326C423 296 446 281 482 281C515 281 552 302 596 279C592 312 575 338 552 360L460 441C441 459 429 481 424 503C440 490 458 486 478 487C505 489 520 494 541 494C575 493 592 478 593 452"
        fill="none"
        stroke={`url(#${gold})`}
        strokeWidth={weight}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="592" cy="446" r={weight + 6} fill="#C9A063" />
    </svg>
  )
}

export function Wordmark({ className = 'text-xl' }) {
  return <span className={`font-brand -mr-[0.3em] tracking-[0.3em] text-maroon ${className}`}>ZAPPR</span>
}

/** Z and name side by side, used in the header. */
export function Logo() {
  return (
    <span className="flex items-center gap-3">
      <ZMark className="h-9" weight={9} />
      <Wordmark />
    </span>
  )
}
