/**
 * The name of the app with a small mark: a sheet of squared paper with a blue header line. `compact` keeps only the mark
 * on a phone, where something else in the header needs the room (the word is still read out). Enlarged text grows only as
 * far as the width of the screen lets the button beside it stay.
 */
export function Wordmark({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-2.5 text-[length:min(var(--text-lg),5.2vw)] leading-[1.3] font-extrabold">
      <svg width="28" height="28" viewBox="0 0 28 28" aria-hidden="true">
        <rect x="1" y="1" width="26" height="26" rx="6" className="fill-surface stroke-accent" strokeWidth="2" />
        <rect x="1" y="1" width="26" height="8" rx="6" className="fill-accent" />
        <rect x="1" y="5" width="26" height="4" className="fill-accent" />
        <path d="M10 9v18M19 9v18M1 18h26" className="stroke-accent" strokeWidth="1.5" />
      </svg>
      <span className={compact ? 'max-sm:sr-only' : undefined}>Grafikomat</span>
    </div>
  )
}
