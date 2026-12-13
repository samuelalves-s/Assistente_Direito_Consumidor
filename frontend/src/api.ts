// Tipos e chamada da API (api/main.py). Em desenvolvimento, o Vite faz proxy de /api.

export type CitacaoApi = {
  inicio: number // posição da citação no texto da resposta
  fim: number
  artigo_id: string | null // null: o artigo não estava entre as fontes
  paragrafo: string | null
  inciso: string | null
  trecho_inicio: number | null // parágrafo citado, no texto do artigo
  trecho_fim: number | null
  problema: string | null // null: a citação confere
}

export type FonteApi = {
  id: string
  rotulo: string // "CDC, Art. 43"
  texto: string
}

export type RespostaApi = {
  texto: string
  citacoes: CitacaoApi[]
  fontes: FonteApi[]
  avisos: string[]
  modelo: string | null
}

// Modelos que podem responder; o primeiro é o padrão
export async function listarModelos(): Promise<string[]> {
  const resposta = await fetch('/api/modelos')
  if (!resposta.ok) throw new Error(`erro ${resposta.status}`)
  const corpo = await resposta.json()
  return corpo.modelos
}

// modelo: escolhido na tela; sem ele, a API usa o padrão com os reservas
export async function perguntar(pergunta: string, modelo?: string): Promise<RespostaApi> {
  let resposta: Response
  try {
    resposta = await fetch('/api/perguntar', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(modelo ? { pergunta, modelo } : { pergunta }),
    })
  } catch {
    throw new Error('Não foi possível falar com a API. Ela está rodando? (./web.sh)')
  }

  if (resposta.status === 502) {
    // Quem responde 502 é o proxy do Vite: a API ainda não abriu a porta 8000, ou caiu
    throw new Error('A API ainda está carregando ou parou. Veja o terminal do web.sh.')
  }
  if (!resposta.ok) {
    const corpo = await resposta.json().catch(() => null)
    const detalhe = typeof corpo?.detail === 'string' ? corpo.detail : `erro ${resposta.status}`
    throw new Error(`Não foi possível responder agora: ${detalhe}`)
  }
  return resposta.json()
}
