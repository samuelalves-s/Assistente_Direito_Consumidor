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
      <h2 className="inicio__titulo">Qual é a sua dúvida?</h2>
      <p className="inicio__texto">
        Conte o que aconteceu com suas palavras. A resposta vem em linguagem simples e cita o artigo da lei
        de onde saiu cada informação: clique na citação para ler o artigo.
      </p>
      <h3 className="inicio__subtitulo">Experimente perguntar</h3>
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
