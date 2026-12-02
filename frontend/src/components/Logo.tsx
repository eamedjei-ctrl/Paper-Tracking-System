// The little paper icon used in the brand mark.
export function Logo() {
  return (
    <span className="brand-mark">
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <path d="M6 3h8l4 4v14H6z" fill="currentColor" />
        <path d="M9 12h6M9 15h4" stroke="var(--accent)" strokeWidth="1.6" strokeLinecap="round" />
      </svg>
    </span>
  );
}
