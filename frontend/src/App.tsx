import { useCallback, useEffect, useState } from 'react'
import { listarModelos, perguntar, type CitacaoApi, type FonteApi, type RespostaApi } from './api'
import { CaixaPergunta } from './components/CaixaPergunta'
import { Exemplos } from './components/Exemplos'
import { IconeBalanca } from './components/Icones'
import { PainelArtigo, type ArtigoAberto } from './components/PainelArtigo'
import { Resposta } from './components/Resposta'

// Cada pergunta é independente: o histórico fica só na tela
type Mensagem =
  | { tipo: 'usuario'; texto: string }
  | { tipo: 'resposta'; resposta: RespostaApi }
  | { tipo: 'erro'; texto: string }

export default function App() {
  const [mensagens, setMensagens] = useState<Mensagem[]>([])
  const [esperando, setEsperando] = useState(false)
  const [artigo, setArtigo] = useState<ArtigoAberto | null>(null)
  const [modelos, setModelos] = useState<string[]>([])
  const [modelo, setModelo] = useState<string | undefined>(undefined)

  // Sem a lista (API ainda subindo), a escolha some e a API usa o padrão
  useEffect(() => {
    listarModelos()
      .then((lista) => {
        setModelos(lista)
        setModelo((atual) => atual ?? lista[0])
      })
      .catch(() => {})
  }, [])

  const enviar = async (pergunta: string) => {
    setMensagens((atuais) => [...atuais, { tipo: 'usuario', texto: pergunta }])
    setEsperando(true)
    try {
      const resposta = await perguntar(pergunta, modelo)
      setMensagens((atuais) => [...atuais, { tipo: 'resposta', resposta }])
    } catch (erro) {
      const texto = erro instanceof Error ? erro.message : String(erro)
      setMensagens((atuais) => [...atuais, { tipo: 'erro', texto }])
    } finally {
      setEsperando(false)
    }
  }

  const abrirCitacao = (resposta: RespostaApi) => (citacao: CitacaoApi) => {
    const fonte = resposta.fontes.find((f) => f.id === citacao.artigo_id)
    if (!fonte) return
    const trecho: [number, number] | null =
      citacao.trecho_inicio !== null && citacao.trecho_fim !== null
        ? [citacao.trecho_inicio, citacao.trecho_fim]
        : null
    setArtigo({ fonte, trecho, problema: citacao.problema })
  }

  const abrirFonte = (fonte: FonteApi) => setArtigo({ fonte, trecho: null, problema: null })
  const fecharArtigo = useCallback(() => setArtigo(null), [])

  return (
    <div className={artigo ? 'app app--com-painel' : 'app'}>
      <header className="topo">
        <IconeBalanca className="topo__marca" />
        <div>
          <h1 className="topo__nome">Assistente de Direitos do Consumidor</h1>
          <p className="topo__base">Código de Defesa do Consumidor e Decreto 7.962/2013</p>
        </div>
      </header>
      <main className="chat">
        {mensagens.length === 0 ? (
          <Exemplos aoEscolher={enviar} />
        ) : (
          <div className="chat__mensagens">
            {mensagens.map((mensagem, i) => {
              if (mensagem.tipo === 'usuario') {
                return (
                  <p key={i} className="mensagem mensagem--usuario">
                    {mensagem.texto}
                  </p>
                )
              }
              if (mensagem.tipo === 'erro') {
                return (
                  <p key={i} className="mensagem mensagem--erro" role="alert">
                    {mensagem.texto}
                  </p>
                )
              }
              return (
                <Resposta
                  key={i}
                  resposta={mensagem.resposta}
                  aoAbrirCitacao={abrirCitacao(mensagem.resposta)}
                  aoAbrirFonte={abrirFonte}
                />
              )
            })}
            {esperando && (
              <p className="mensagem mensagem--esperando" role="status">
                <span className="pontos" aria-hidden="true">
                  <span />
                  <span />
                  <span />
                </span>
                <span>Buscando nos artigos...</span>
              </p>
            )}
          </div>
        )}
        <CaixaPergunta
          desabilitada={esperando}
          aoEnviar={enviar}
          modelos={modelos}
          modelo={modelo}
          aoEscolherModelo={setModelo}
        />
      </main>

      {artigo && <PainelArtigo aberto={artigo} aoFechar={fecharArtigo} />}
    </div>
  )
}
