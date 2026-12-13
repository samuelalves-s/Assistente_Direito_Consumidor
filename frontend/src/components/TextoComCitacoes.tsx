import type { CitacaoApi } from '../api'

type Props = {
  texto: string
  citacoes: CitacaoApi[]
  aoAbrir: (citacao: CitacaoApi) => void
}

// Corta o texto da resposta nas posições das citações (calculadas pela API)
// e transforma cada citação em um botão que abre o artigo.
export function TextoComCitacoes({ texto, citacoes, aoAbrir }: Props) {
  const partes: React.ReactNode[] = []
  let cursor = 0

  const ordenadas = [...citacoes].sort((a, b) => a.inicio - b.inicio)
  ordenadas.forEach((citacao, i) => {
    partes.push(texto.slice(cursor, citacao.inicio))
    const trecho = texto.slice(citacao.inicio, citacao.fim)

    if (citacao.artigo_id === null) {
      // Artigo fora das fontes: não há o que abrir
      partes.push(
        <span key={i} className="citacao citacao--suspeita" title={citacao.problema ?? undefined}>
          {trecho}
        </span>,
      )
    } else {
      partes.push(
        <button
          key={i}
          type="button"
          className={citacao.problema ? 'citacao citacao--aviso' : 'citacao'}
          title={citacao.problema ?? 'Ver o artigo'}
          onClick={() => aoAbrir(citacao)}
        >
          {trecho}
        </button>,
      )
    }
    cursor = citacao.fim
  })
  partes.push(texto.slice(cursor))

  return <p className="resposta__texto">{partes}</p>
}
