import { useState } from 'react'
import { IconeEnviar } from './Icones'

type Props = {
  desabilitada: boolean
  aoEnviar: (pergunta: string) => void
  modelos: string[] // vazio: a lista não carregou, a escolha não aparece
  modelo: string | undefined
  aoEscolherModelo: (modelo: string) => void
}

export function CaixaPergunta({ desabilitada, aoEnviar, modelos, modelo, aoEscolherModelo }: Props) {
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
      {modelos.length > 0 && (
        <label className="caixa__modelo">
          <span>Modelo</span>
          <select value={modelo} onChange={(evento) => aoEscolherModelo(evento.target.value)}>
            {modelos.map((nome) => (
              <option key={nome} value={nome}>
                {nome}
              </option>
            ))}
          </select>
        </label>
      )}
      <div className="caixa__linha">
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
      </div>
    </form>
  )
}
