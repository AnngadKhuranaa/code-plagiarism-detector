/**
 * Doppel mark: a `{` and a `}` pushed together so their inner curves overlap; the
 * overlap is the highlighted lens, the "match". Original artwork, no third-party marks.
 */
export function LogoMark({ size = 28, className }: { size?: number; className?: string }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 32 32"
      fill="none"
      aria-hidden="true"
      className={className}
    >
      {/* lens: intersection of the two brackets */}
      <path
        d="M16 7.5C12.6 10.6 12.6 21.4 16 24.5C19.4 21.4 19.4 10.6 16 7.5Z"
        fill="#FFE066"
        fillOpacity="0.9"
      />
      {/* left bracket { */}
      <path
        d="M14 4.5C10.6 4.5 10.2 6.4 10.2 9v2.6c0 2-1.1 3.4-3.7 4.4 2.6 1 3.7 2.4 3.7 4.4V23c0 2.6.4 4.5 3.8 4.5"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      {/* right bracket } */}
      <path
        d="M18 4.5c3.4 0 3.8 1.9 3.8 4.5v2.6c0 2 1.1 3.4 3.7 4.4-2.6 1-3.7 2.4-3.7 4.4V23c0 2.6-.4 4.5-3.8 4.5"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function Logo({ size = 28 }: { size?: number }) {
  return (
    <span className="inline-flex items-center gap-2 text-ink">
      <LogoMark size={size} />
      <span className="text-lg font-semibold tracking-tight">Doppel</span>
    </span>
  );
}
