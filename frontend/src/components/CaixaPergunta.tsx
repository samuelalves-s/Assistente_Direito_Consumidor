import { useState } from 'react'

type Props = {
  desabilitada: boolean
  aoEnviar: (pergunta: string) => void
}

export function CaixaPergunta({ desabilitada, aoEnviar }: Props) {
  const [texto, setTexto] = useState('')

  const enviar = () => {
    const pergunta = texto.trim()
    if (!pergunta || desabilitada) return
    aoEnviar(pergunta)
    setTexto('')
  }

  return (
    <form
      className="caixa"
      onSubmit={(evento) => {
        evento.preventDefault()
        enviar()
      }}
    >
      <textarea
        aria-label="Sua pergunta"
        placeholder="Escreva sua dúvida sobre direitos do consumidor..."
        rows={2}
        value={texto}
        onChange={(evento) => setTexto(evento.target.value)}
        onKeyDown={(evento) => {
          // Enter envia; Shift+Enter quebra a linha
          if (evento.key === 'Enter' && !evento.shiftKey) {
            evento.preventDefault()
            enviar()
          }
        }}
      />
      <button type="submit" disabled={desabilitada || !texto.trim()}>
        Enviar
      </button>
    </form>
  )
}
