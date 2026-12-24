# superorion-evals

Mede uma pergunta: **com o mesmo modelo e a mesma tarefa, o SuperOrion acerta mais, ou gasta menos por acerto, do que o Claude Code sozinho?**

O [SuperOrion](https://enzofelyx-dev.vercel.app/apps/superorion) é o meu orquestrador de agentes de IA para desenvolvimento de software. O código dele é privado; aqui ficam só as tarefas, o medidor e os resultados.

## Como funciona

1. Cada tarefa sai do histórico de um projeto meu que já é público. O código volta ao commit anterior à mudança.
2. O `orion avaliar` entrega o mesmo pedido às variantes abaixo, sempre numa cópia limpa e sem o histórico.
3. O medidor aplica as mudanças do agente em outra cópia e roda **testes que ele nunca viu**.

| Variante | O que tem |
| --- | --- |
| `puro` | Claude Code só com a tarefa e as regras do projeto |
| `completo` | SuperOrion inteiro: agentes, referências, aprendizados e revisor |
| `sem-revisor` | Igual ao completo, menos o revisor |
| `leve` | SuperOrion com um agente só; o revisor entra apenas em mudança delicada ou grande |

## O que conta como acerto

Estas regras foram escritas antes da primeira execução:

- **Certa:** o agente terminou, todos os testes ocultos passaram, e o lint e os tipos do projeto também.
- **Errada:** qualquer outra coisa, inclusive passar de US$ 3 ou de 45 minutos.
- **Custo por acerto:** o gasto de todas as execuções da variante, com as erradas, dividido pelos acertos.
- **Fora do escopo:** arquivos de código alterados que a tarefa não pedia. É informado, mas não muda a nota.
- Nenhuma execução é repetida nem descartada, e todas aparecem no relatório.

## Qualidade

Passar nos testes não diz se o código ficou bom. O `evals qualidade` conta, no que a mudança trouxe ao código do app: `any`, `catch` que não trata o erro (só comentário conta como vazio) e cor fixa fora do arquivo de cores. Também diz se vieram testes. É uma contagem por texto, sem julgar o resto do código, e não muda a nota. Entrou depois das rodadas `piloto` e `dificeis`, e as execuções delas foram contadas depois.

## Meta do modo leve

Escrita antes da primeira execução dele: acertar as 5 tarefas, custar por acerto até 1,3 vez o `puro` e não quebrar mais regras de qualidade que o `completo`. Se falhar, o resultado sai do mesmo jeito.

## Confirmação do modo leve

Escrita antes de rodar. Duas tarefas novas, de outro app meu (o Pinny), só com `puro` e `leve`, uma execução de cada. O modo leve não mudou depois da rodada `leve`. Meta: acertar as 2, custar por acerto até 1,3 vez o `puro` e não quebrar mais regras de qualidade do que ele. Se falhar, o resultado sai do mesmo jeito.

- `pinny-titulo-inventado`: a IA do iPhone punha no cartão palavras que a pessoa não disse.
- `pinny-prazo-parado`: o prazo do cartão não acompanhava o relógio com a tela aberta.

Além da solução real, conferi que os testes ocultos das duas aceitam uma segunda solução certa, escrita de outro jeito.

## Rodar

Precisa de [uv](https://docs.astral.sh/uv/), Node 22 ou mais novo e git.

```bash
uv sync
uv run evals validar                 # os testes ocultos falham antes e passam com a solução real
uv run evals rodar piloto --teto 10  # GASTA TOKENS; precisa do SuperOrion instalado
uv run evals medir piloto            # dá as notas e escreve resultados/piloto/
uv run evals qualidade piloto        # conta regras de qualidade quebradas; só lê os patches
uv run evals rodar leve --teto 6 --variante leve  # só uma variante
uv run evals --tarefa marketplace-sessao-cai rodar dificeis --teto 5  # só algumas tarefas
uv run evals busca perguntas.json    # mede a busca de aprendizados; usa só o Ollama
```

O `rodar` para antes de uma execução que poderia passar do teto e, se for chamado de novo, continua de onde parou.

**Atenção:** o `medir` executa o código que o agente escreveu, fora de sandbox.

## Uma tarefa por dentro

```
tarefas/<id>/
  tarefa.json    o que o agente recebe
  medidor.json   o que só o medidor sabe: solução real, preparo, comando e escopo
  ocultos/       os testes que o agente não vê
```

## Rodadas

- **piloto:** 2 tarefas, 3 variantes, uma execução de cada.
- **dificeis:** 3 tarefas, 3 variantes, uma execução de cada. Tem duas notas, porque o teste oculto de `marketplace-sessao-cai` estava errado: ele reprovava a solução que cria um segundo cliente axios só para renovar o token, e o pedido não proibia isso. Só vi o erro depois do resultado, lendo as execuções reprovadas. A nota original está em `resultados/dificeis-nota-original/`, e a nota com o teste corrigido, das mesmas execuções, em `resultados/dificeis/`. O teste de `marketplace-conta-anterior` tinha a mesma falha, sem efeito na nota, e também foi corrigido.
- **leve:** o modo leve nas mesmas 5 tarefas, uma execução de cada (US$ 1,62). Acertou as 5 e não quebrou nenhuma regra de qualidade contada, mas **não cumpriu a meta de custo**: US$ 0,324 por acerto, 1,33 vez o `puro`, e o limite era 1,3. As outras três variantes vêm das rodadas `piloto` e `dificeis`.

| Variante | Acertos | Custo por acerto | Contra o `puro` | Regras quebradas |
| --- | --- | --- | --- | --- |
| `puro` | 5 de 5 | US$ 0,244 | 1,00x | 2 |
| `leve` | 5 de 5 | US$ 0,324 | 1,33x | 0 |
| `sem-revisor` | 5 de 5 | US$ 0,463 | 1,89x | 0 |
| `completo` | 5 de 5 | US$ 0,550 | 2,25x | 0 |

As duas execuções do `leve` com revisor custaram US$ 0,49 e US$ 0,48; as três sem ele, de US$ 0,20 a US$ 0,25. O modo leve não vai ser ajustado com base nestas 5 tarefas: a próxima medição usa tarefas novas, de outro app.

- **confirmacao:** as 2 tarefas do Pinny, com `puro` e `leve`, uma execução de cada (US$ 2,80). Os dois acertaram as 2 e não quebraram regra de qualidade contada, mas o `leve` **não cumpriu a meta de custo** de novo: US$ 0,811 por acerto contra US$ 0,590, ou 1,37 vez. Somando as 7 tarefas, 1,35 vez.

Uma observação dessa rodada, feita depois do resultado e que não muda a nota: as 2 execuções do `puro` entregaram o `npm test` do projeto falhando, por testes desatualizados ou mal escritos, sem defeito conhecido no app. As 2 do `leve` entregaram tudo passando, porque o `orion` devolveu a falha uma vez. São só 2 casos.

- **busca:** a busca de aprendizados do `orion`, com 30 perguntas (não gasta tokens). A nota certa ficou entre os 3 primeiros trechos em 23 de 26 perguntas, mas só chegaria ao agente em **6 de 26**, porque o corte de relevância (0,50) barra o resto. Dos 7 trechos que passaram, 6 eram úteis, e nas 4 perguntas sem resposta a busca não trouxe nada. As perguntas foram escritas pelo Claude e as respostas certas, conferidas por mim antes de rodar. O corte não foi ajustado nessa rodada.
- **busca, corte novo:** 0,37 no lugar de 0,50, e o 2º e o 3º trecho só entram com 90% da relevância do 1º. Em 20 perguntas novas, com as metas escritas antes, a nota certa chegou ao agente em **8 de 14** (com o corte antigo, 2), e a meta era 11: **não cumpriu**. As outras duas metas foram cumpridas: 8 de 11 trechos úteis, e nada entregue nas 6 sem resposta. Mantive o corte novo mesmo assim. Os números estão em `resultados/busca/relatorio.md`.

## O revisor

`evals revisoes` mede só o agente revisor do SuperOrion: ele acha o defeito, e quantas vezes reclama à toa?

São 20 mudanças reais dos meus apps, em `revisoes/`: 14 com um defeito que eu plantei (um por mudança) e 6 como foram feitas. O revisor recebe a mudança ainda sem commit, sem os testes dela, e não sabe que há defeitos plantados.

- **Defeito justo:** lint, tipos e testes que o projeto já tinha não podem acusá-lo. `evals revisoes validar` confere.
- **Duas variantes:** `revisor`, com o agente e as regras do SuperOrion, e `simples`, o Claude Code com o mesmo pedido, o mesmo modelo e as mesmas ferramentas.
- **Achou:** apontou o arquivo certo e citou o problema. Quando só um dos dois bate, eu leio e decido, e a decisão fica em `resultados/<rodada>/conferencia.json`. Os "achou" também são lidos, porque a pista pode bater por acaso.
- **Alarme falso:** achado errado numa das 6 mudanças sem defeito plantado. Achado certo nelas não conta contra o revisor.

```bash
uv run evals revisoes validar                     # não gasta tokens
uv run evals revisoes rodar revisor-2 --teto 15   # GASTA TOKENS, até US$ 1 por revisão
uv run evals revisoes medir revisor-2
```

**Metas, escritas antes de rodar:** o `revisor` acha pelo menos 10 dos 14 defeitos, dá alarme falso em no máximo 2 das 6 mudanças e acha pelo menos 2 defeitos a mais que o `simples`. Se falhar, o resultado sai do mesmo jeito.

A rodada `revisor-1` parou na primeira mudança: o medidor pedia a resposta por uma ferramenta que o agente `revisor` não tem, e a revisão dele não pôde ser lida. Agora os dois terminam a resposta com a lista em texto. A `revisor-2` começa do zero, com as mesmas mudanças, pistas e metas.

**Resultado da `revisor-2`** (40 revisões, US$ 6,50; achados lidos um por um em `resultados/revisor-2/conferencia.md`):

| Meta | `revisor` | `simples` | Cumprida |
| --- | --- | --- | --- |
| Achar 10 dos 14 defeitos | 14 | 14 | sim |
| Alarme falso em até 2 das 6 mudanças | 1 | 1 | sim |
| Achar 2 a mais que o `simples` | empate | empate | **não** |

Os dois custaram US$ 0,16 por revisão. Revisar pegou o que lint, tipos e testes deixaram passar, mas as instruções do SuperOrion não mostraram vantagem sobre um pedido simples. Como os dois acharam tudo, estes defeitos são fáceis demais para separá-los. As revisões rodaram quatro por vez, então os tempos do relatório não servem para comparação.

O que esta medição não mostra: os defeitos são meus, e não de um agente; o revisor roda sozinho, e no SuperOrion ele é chamado por outro agente, que lhe passa as referências; e é uma execução de cada.

## Limites

- O piloto tem duas tarefas e uma execução de cada: serve para testar o medidor, não para concluir nada sobre o SuperOrion.
- Nas três tarefas difíceis (`marketplace-sessao-cai`, `marketplace-conta-anterior` e `marketplace-lembrete-atrasado`), o projeto ainda não tinha testes, lint nem script de tipos. Quem decide são só os testes ocultos, e o Jest é instalado só na cópia do medidor.
- O `CLAUDE.md` do Pinny nessas versões tem mais de 100 mil caracteres, e toda variante o lê: o custo dessas duas tarefas não se compara com o das outras.
- As perguntas da busca ficam fora daqui, porque citam as minhas notas. O resultado traz só as contas.
- As tarefas são de apps meus, em React Native. O resultado pode ser outro em projetos diferentes.
- As soluções são públicas no GitHub. O agente não recebe o histórico, e a rede dos comandos dele só alcança o npm e a Expo, mas a busca na web do Claude Code não passa por esse bloqueio. O relatório mostra quantas buscas houve em cada execução, para eu ler as que tiverem alguma.

## Desenvolver

```bash
uv run pytest && uv run ruff check && uv run mypy
```
