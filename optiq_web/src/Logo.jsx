export function LogoMark({ size = 30 }) {
  return (
    <svg viewBox="0 0 48 48" width={size} height={size} aria-hidden="true">
      <defs><linearGradient id="lgm" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#7be3a6" /><stop offset="1" stopColor="#1f9d6b" /></linearGradient></defs>
      <rect width="48" height="48" rx="13" fill="url(#lgm)" />
      <circle cx="22" cy="22" r="10" fill="none" stroke="#06241c" strokeWidth="4.5" />
      <path d="M27 27c6 0 11 4 12 11-7 0-12-4-12-11z" fill="#06241c" />
    </svg>
  );
}
export const Brand = ({ size = 30 }) => <span className="brand-lockup"><LogoMark size={size} /><span>Opti<b>Q</b></span></span>;
