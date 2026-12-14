/** FTS logo mark from the Figma file (component "LogoMark", option B). */
export function Logo({ size = 40, tone = 'light' }: { size?: number; tone?: 'light' | 'dark' }) {
  const tile = tone === 'light' ? '#01356D' : '#016CA5';
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" fill="none" aria-hidden="true" focusable="false">
      <rect width="64" height="64" rx="16" fill={tile} />
      <path d="M22 16h22M22 16v32M22 31h15" stroke="#FFFFFF" strokeWidth="7" strokeLinecap="round" />
      <circle cx="45" cy="46" r="5" fill="#04BFDF" />
    </svg>
  );
}
