import { useEffect, useRef } from 'react'
import type { FonteApi } from '../api'
import { IconeAlerta, IconeFechar } from './Icones'

export type ArtigoAberto = {
  fonte: FonteApi
  trecho: [number, number] | null // parágrafo citado, para destacar
  problema: string | null
}

type Props = {
  aberto: ArtigoAberto
  aoFechar: () => void
}

export function PainelArtigo({ aberto, aoFechar }: Props) {
  const { fonte, trecho, problema } = aberto
  const destaque = useRef<HTMLElement>(null)

  // Esc fecha o painel
  useEffect(() => {
    const aoTeclar = (evento: KeyboardEvent) => {
      if (evento.key === 'Escape') aoFechar()
    }
    window.addEventListener('keydown', aoTeclar)
    return () => window.removeEventListener('keydown', aoTeclar)
  }, [aoFechar])

  // Leva o parágrafo citado para a vista
  useEffect(() => {
    destaque.current?.scrollIntoView?.({ block: 'center', behavior: 'smooth' })
  }, [fonte.id, trecho])

  const texto = fonte.texto
  const conteudo = trecho ? (
    <>
      {texto.slice(0, trecho[0])}
      <mark ref={destaque}>{texto.slice(trecho[0], trecho[1])}</mark>
      {texto.slice(trecho[1])}
    </>
  ) : (
    texto
  )

  return (
    <aside className="painel" role="dialog" aria-label={fonte.rotulo}>
      <header className="painel__cabecalho">
        <div>
          <p className="painel__lei">Texto da lei</p>
          <h2>{fonte.rotulo}</h2>
        </div>
        <button type="button" className="painel__fechar" aria-label="Fechar" onClick={aoFechar}>
          <IconeFechar />
        </button>
      </header>
      {problema && (
        <p className="painel__aviso">
          <IconeAlerta /> {problema}
        </p>
      )}
      <div className="painel__texto">{conteudo}</div>
    </aside>
  )
}
