import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import type { RespostaApi } from './api'

// ----- dados falsos, no formato da API -----

const TEXTO_ART43 = [
  'Art. 43. O consumidor terá acesso às informações existentes em cadastros.',
  '§ 1° Os cadastros devem ser objetivos, claros, verdadeiros.',
  '§ 2° A abertura de cadastro deverá ser comunicada por escrito ao consumidor.',
].join('\n')

const TEXTO_ART26 = 'Art. 26. O direito de reclamar caduca em:\nI - trinta dias;\nII - noventa dias.'

const TEXTO =
  'Avise por escrito (Art. 43, § 2º, do CDC). Outro (Art. 42, do CDC). Prazo (Art. 26, inciso III, do CDC).'

function citacao(trecho: string, extra: Partial<RespostaApi['citacoes'][0]>) {
  const inicio = TEXTO.indexOf(trecho)
  return {
    inicio,
    fim: inicio + trecho.length,
    artigo_id: null,
    paragrafo: null,
    inciso: null,
    trecho_inicio: null,
    trecho_fim: null,
    problema: null,
    ...extra,
  }
}

const RESPOSTA: RespostaApi = {
  texto: TEXTO,
  citacoes: [
    citacao('Art. 43, § 2º, do CDC', {
      artigo_id: 'cdc-art-43',
      paragrafo: '2',
      trecho_inicio: TEXTO_ART43.indexOf('§ 2°'),
      trecho_fim: TEXTO_ART43.length,
    }),
    citacao('Art. 42, do CDC', { problema: 'Art. 42, do CDC não estava entre os artigos consultados' }),
    citacao('Art. 26, inciso III, do CDC', {
      artigo_id: 'cdc-art-26',
      inciso: 'III',
      problema: 'Art. 26, inciso III, do CDC: o inciso não existe no caput',
    }),
  ],
  fontes: [
    { id: 'cdc-art-43', rotulo: 'CDC, Art. 43', texto: TEXTO_ART43 },
    { id: 'cdc-art-26', rotulo: 'CDC, Art. 26', texto: TEXTO_ART26 },
  ],
  avisos: ['Art. 42, do CDC não estava entre os artigos consultados'],
  modelo: 'gemini-4-hydrogen',
}

function respostaHttp(corpo: unknown, status = 200) {
  return new Response(JSON.stringify(corpo), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

const MODELOS = ['gemini-3.5-flash-lite', 'gemini-4-hydrogen']

// /api/modelos responde sempre a lista acima; `fn` registra só as perguntas
function fetchFalso(
  impl: () => Promise<Response>,
  modelos: () => Promise<Response> = async () => respostaHttp({ modelos: MODELOS }),
) {
  const fn = vi.fn((_url: string, _opcoes?: RequestInit) => impl())
  vi.stubGlobal('fetch', (url: string, opcoes?: RequestInit) => (url === '/api/modelos' ? modelos() : fn(url, opcoes)))
  return fn
}

async function perguntar(texto = 'spc') {
  const usuario = userEvent.setup()
  await usuario.type(screen.getByLabelText('Sua pergunta'), texto)
  await usuario.click(screen.getByRole('button', { name: 'Enviar' }))
  return usuario
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('chat', () => {
  it('exemplos enviam a pergunta', async () => {
    const fetch = fetchFalso(async () => respostaHttp(RESPOSTA))
    render(<App />)
    const exemplo = 'A loja colocou meu nome no SPC sem me avisar'
    await screen.findByRole('option', { name: MODELOS[0] })
    await userEvent.setup().click(screen.getByRole('button', { name: exemplo }))
    expect(fetch).toHaveBeenCalledOnce()
    const [, opcoes] = fetch.mock.calls[0] as unknown as [string, RequestInit]
    expect(JSON.parse(opcoes.body as string)).toEqual({
      pergunta: exemplo,
      modelo: MODELOS[0],
    })
  })

  it('citação vira link e abre o painel com o trecho destacado', async () => {
    fetchFalso(async () => respostaHttp(RESPOSTA))
    render(<App />)
    const usuario = await perguntar()
    await usuario.click(await screen.findByRole('button', { name: 'Art. 43, § 2º, do CDC' }))
    const painel = screen.getByRole('dialog', { name: 'CDC, Art. 43' })
    const destaque = within(painel).getByText(/§ 2° A abertura de cadastro/)
    expect(destaque.tagName).toBe('MARK')
    expect(destaque.textContent).not.toContain('§ 1°')
  })

  it('citação sem artigo não é clicável e mostra o problema', async () => {
    fetchFalso(async () => respostaHttp(RESPOSTA))
    render(<App />)
    await perguntar()
    const suspeita = await screen.findByText('Art. 42, do CDC')
    expect(suspeita.closest('button')).toBeNull()
    expect(suspeita).toHaveAttribute('title', expect.stringContaining('não estava entre os artigos'))
  })

  it('citação com problema abre o artigo com o aviso', async () => {
    fetchFalso(async () => respostaHttp(RESPOSTA))
    render(<App />)
    const usuario = await perguntar()
    await usuario.click(await screen.findByRole('button', { name: 'Art. 26, inciso III, do CDC' }))
    const painel = screen.getByRole('dialog', { name: 'CDC, Art. 26' })
    expect(within(painel).getByText(/o inciso não existe no caput/)).toBeInTheDocument()
  })

  it('envio desabilitado durante a espera', async () => {
    fetchFalso(() => new Promise<Response>(() => {}))
    render(<App />)
    await perguntar()
    expect(await screen.findByText('Buscando nos artigos...')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Enviar' })).toBeDisabled()
  })

  it('erro 503 mostra a mensagem e deixa enviar de novo', async () => {
    fetchFalso(async () => respostaHttp({ detail: 'sem cota' }, 503))
    render(<App />)
    const usuario = await perguntar()
    expect(await screen.findByText(/sem cota/)).toBeInTheDocument()
    await usuario.type(screen.getByLabelText('Sua pergunta'), 'outra')
    expect(screen.getByRole('button', { name: 'Enviar' })).toBeEnabled()
  })

  it('502 do proxy (API carregando ou parada) explica o que fazer', async () => {
    // O proxy do Vite devolve 502 sem corpo quando a porta 8000 não responde
    fetchFalso(async () => new Response('', { status: 502 }))
    render(<App />)
    await perguntar()
    expect(
      await screen.findByText('A API ainda está carregando ou parou. Veja o terminal do web.sh.'),
    ).toBeInTheDocument()
  })

  it('API fora do ar mostra erro', async () => {
    fetchFalso(() => Promise.reject(new TypeError('Failed to fetch')))
    render(<App />)
    await perguntar()
    expect(await screen.findByText(/API/)).toBeInTheDocument()
  })

  it('painel troca de artigo e fecha com Esc', async () => {
    fetchFalso(async () => respostaHttp(RESPOSTA))
    render(<App />)
    const usuario = await perguntar()
    const fontes = await screen.findByRole('list', { name: 'Fontes' })
    await usuario.click(within(fontes).getByRole('button', { name: 'CDC, Art. 43' }))
    expect(screen.getByRole('dialog', { name: 'CDC, Art. 43' })).toBeInTheDocument()
    await usuario.click(within(fontes).getByRole('button', { name: 'CDC, Art. 26' }))
    expect(screen.getByRole('dialog', { name: 'CDC, Art. 26' })).toBeInTheDocument()
    await usuario.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('aviso jurídico em cada resposta', async () => {
    fetchFalso(async () => respostaHttp(RESPOSTA))
    render(<App />)
    await perguntar()
    expect(await screen.findByText(/Informativo, não substitui orientação jurídica/)).toBeInTheDocument()
  })

  it('Enter envia e Shift+Enter quebra a linha', async () => {
    const fetch = fetchFalso(async () => respostaHttp(RESPOSTA))
    render(<App />)
    const usuario = userEvent.setup()
    await screen.findByRole('option', { name: MODELOS[0] })
    const caixa = screen.getByLabelText('Sua pergunta')
    await usuario.type(caixa, 'linha 1{Shift>}{Enter}{/Shift}linha 2')
    expect(fetch).not.toHaveBeenCalled()
    await usuario.type(caixa, '{Enter}')
    expect(fetch).toHaveBeenCalledOnce()
    const [, opcoes] = fetch.mock.calls[0] as unknown as [string, RequestInit]
    expect(JSON.parse(opcoes.body as string)).toEqual({
      pergunta: 'linha 1\nlinha 2',
      modelo: MODELOS[0],
    })
  })

  it('modelo escolhido vai na pergunta e aparece na resposta', async () => {
    const fetch = fetchFalso(async () => respostaHttp({ ...RESPOSTA, modelo: MODELOS[1] }))
    render(<App />)
    const usuario = userEvent.setup()
    const lista = await screen.findByRole('combobox', { name: 'Modelo' })
    await screen.findByRole('option', { name: MODELOS[1] })
    expect(lista).toHaveValue(MODELOS[0])
    await usuario.selectOptions(lista, MODELOS[1])
    await perguntar()
    const [, opcoes] = fetch.mock.calls[0] as unknown as [string, RequestInit]
    expect(JSON.parse(opcoes.body as string)).toEqual({
      pergunta: 'spc',
      modelo: MODELOS[1],
    })
    expect(await screen.findByText(`Respondido por ${MODELOS[1]}`)).toBeInTheDocument()
  })

  it('sem a lista de modelos, pergunta sem escolher modelo', async () => {
    const fetch = fetchFalso(
      async () => respostaHttp(RESPOSTA),
      () => Promise.reject(new TypeError('x')),
    )
    render(<App />)
    await perguntar()
    expect(screen.queryByRole('combobox', { name: 'Modelo' })).toBeNull()
    const [, opcoes] = fetch.mock.calls[0] as unknown as [string, RequestInit]
    expect(JSON.parse(opcoes.body as string)).toEqual({ pergunta: 'spc' })
  })
})
