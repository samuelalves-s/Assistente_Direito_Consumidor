export const EXEMPLOS = [
  'Comprei um celular pela internet e me arrependi, posso devolver?',
  'Minha geladeira parou de funcionar depois de 2 meses, quanto tempo eu tenho pra reclamar?',
  'A loja colocou meu nome no SPC sem me avisar',
  'A academia não quer cancelar meu plano e fica cobrando no cartão',
]

type Props = {
  aoEscolher: (pergunta: string) => void
}

export function Exemplos({ aoEscolher }: Props) {
  return (
    <section className="inicio">
      <h1>Assistente de Direitos do Consumidor</h1>
      <p>
        Tire dúvidas sobre o Código de Defesa do Consumidor em linguagem simples. Cada resposta cita o
        artigo da lei de onde veio a informação: clique na citação para ler o artigo.
      </p>
      <h2>Experimente perguntar</h2>
      <ul className="inicio__exemplos">
        {EXEMPLOS.map((exemplo) => (
          <li key={exemplo}>
            <button type="button" onClick={() => aoEscolher(exemplo)}>
              {exemplo}
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}
