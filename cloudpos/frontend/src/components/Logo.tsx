/** Logotipo de CloudPOS: nube con un ticket. Decorativo: el nombre ya va escrito al lado. */
export function LogoMark({ className = 'h-9 w-9' }: { className?: string }) {
  return (
    <svg viewBox="0 0 512 512" className={className} aria-hidden="true" focusable="false">
      <rect width="512" height="512" rx="112" fill="#143A2C" />
      <g transform="translate(256 256) scale(.72) translate(-512 -448)">
        <circle cx="395" cy="455" r="75" fill="#7DCFB6"/>
        <circle cx="535" cy="377" r="95" fill="#7DCFB6"/>
        <circle cx="630" cy="455" r="75" fill="#7DCFB6"/>
        <rect x="395" y="380" width="235" height="150" fill="#7DCFB6"/>
        <circle cx="535" cy="450" r="75" fill="#7DCFB6"/>
        <circle cx="395" cy="455" r="53" fill="#143A2C"/>
        <circle cx="535" cy="377" r="73" fill="#143A2C"/>
        <circle cx="630" cy="455" r="53" fill="#143A2C"/>
        <rect x="395" y="402" width="235" height="106" fill="#143A2C"/>
        <circle cx="535" cy="450" r="55" fill="#143A2C"/>
        <rect x="418" y="490" width="186" height="50" fill="#143A2C"/>
        <path d="M442 438a8 8 0 0 1 8-8h122a8 8 0 0 1 8 8v165l-17-12-17 12-17-12-17 12-17-12-17 12-17-12-17 12z" fill="#FDFBF1"/>
        <g stroke="#143A2C" strokeWidth="10" strokeLinecap="round">
        <path d="M466 479h28M508 479h14M531 479h14M466 497h56M531 497h14M521 568h28"/>
        </g>
        <circle cx="581" cy="431" r="19" fill="#FC9F5B"/>
      </g>
    </svg>
  )
}
