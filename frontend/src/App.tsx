import { useCallback, useState } from 'react'
import { perguntar, type CitacaoApi, type FonteApi, type RespostaApi } from './api'
import { CaixaPergunta } from './components/CaixaPergunta'
import { Exemplos } from './components/Exemplos'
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

  const enviar = async (pergunta: string) => {
    setMensagens((atuais) => [...atuais, { tipo: 'usuario', texto: pergunta }])
    setEsperando(true)
    try {
      const resposta = await perguntar(pergunta)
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
                Buscando nos artigos...
              </p>
            )}
          </div>
        )}
        <CaixaPergunta desabilitada={esperando} aoEnviar={enviar} />
      </main>

      {artigo && <PainelArtigo aberto={artigo} aoFechar={fecharArtigo} />}
    </div>
  )
}
