// Ícones em SVG, todos com o mesmo traço (24px, stroke 1.75), no lugar de emojis.

type Props = { className?: string }

function Icone({ className, children }: Props & { children: React.ReactNode }) {
  return (
    <svg
      className={className ? `icone ${className}` : 'icone'}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.75}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      {children}
    </svg>
  )
}

export function IconeLivro(props: Props) {
  return (
    <Icone {...props}>
      <path d="M4 5.5A1.5 1.5 0 0 1 5.5 4H11v15H5.5A1.5 1.5 0 0 0 4 20.5z" />
      <path d="M20 5.5A1.5 1.5 0 0 0 18.5 4H13v15h5.5a1.5 1.5 0 0 1 1.5 1.5z" />
    </Icone>
  )
}

export function IconeAlerta(props: Props) {
  return (
    <Icone {...props}>
      <path d="M10.3 4.2 2.8 17.5A2 2 0 0 0 4.5 20.5h15a2 2 0 0 0 1.7-3L13.7 4.2a2 2 0 0 0-3.4 0z" />
      <path d="M12 9.5v4" />
      <path d="M12 17h.01" />
    </Icone>
  )
}

export function IconeInfo(props: Props) {
  return (
    <Icone {...props}>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 11v5" />
      <path d="M12 8h.01" />
    </Icone>
  )
}

export function IconeFechar(props: Props) {
  return (
    <Icone {...props}>
      <path d="M6 6l12 12" />
      <path d="M18 6 6 18" />
    </Icone>
  )
}

export function IconeEnviar(props: Props) {
  return (
    <Icone {...props}>
      <path d="M5 12h14" />
      <path d="m13 6 6 6-6 6" />
    </Icone>
  )
}

export function IconeBalanca(props: Props) {
  return (
    <Icone {...props}>
      <path d="M12 4v16" />
      <path d="M8 20h8" />
      <path d="M5 7h14" />
      <path d="m5 7-3 6a3 3 0 0 0 6 0z" />
      <path d="m19 7-3 6a3 3 0 0 0 6 0z" />
    </Icone>
  )
}
