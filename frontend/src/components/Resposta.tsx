import type { CitacaoApi, FonteApi, RespostaApi } from '../api'
import { IconeAlerta, IconeInfo, IconeLivro } from './Icones'
import { TextoComCitacoes } from './TextoComCitacoes'

// O aviso jurídico vem do código, não do LLM: aparece sempre
export const AVISO_JURIDICO = 'Informativo, não substitui orientação jurídica.'

type Props = {
  resposta: RespostaApi
  aoAbrirCitacao: (citacao: CitacaoApi) => void
  aoAbrirFonte: (fonte: FonteApi) => void
}

export function Resposta({ resposta, aoAbrirCitacao, aoAbrirFonte }: Props) {
  return (
    <article className="mensagem mensagem--resposta">
      <TextoComCitacoes texto={resposta.texto} citacoes={resposta.citacoes} aoAbrir={aoAbrirCitacao} />

      <h3 className="resposta__titulo">
        <IconeLivro /> Fontes consultadas
      </h3>
      <ul className="resposta__fontes" aria-label="Fontes">
        {resposta.fontes.map((fonte) => (
          <li key={fonte.id}>
            <button type="button" className="fonte" onClick={() => aoAbrirFonte(fonte)}>
              {fonte.rotulo}
            </button>
          </li>
        ))}
      </ul>

      {resposta.avisos.length > 0 && (
        <div className="resposta__avisos">
          <h3 className="resposta__titulo">
            <IconeAlerta /> Conferência das citações
          </h3>
          <ul>
            {resposta.avisos.map((aviso) => (
              <li key={aviso}>{aviso}</li>
            ))}
          </ul>
        </div>
      )}

      <p className="resposta__juridico">
        <IconeInfo /> {AVISO_JURIDICO}
      </p>
      {resposta.modelo && <p className="resposta__modelo">Respondido por {resposta.modelo}</p>}
    </article>
  )
}
