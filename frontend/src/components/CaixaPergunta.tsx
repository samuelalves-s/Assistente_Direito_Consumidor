import { useState } from 'react'
import { IconeEnviar } from './Icones'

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
        placeholder="Ex.: comprei um produto com defeito, o que posso exigir?"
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
        Enviar <IconeEnviar />
      </button>
    </form>
  )
}
