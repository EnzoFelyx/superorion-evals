# Método e rodadas, em detalhe

As regras, as metas e o resultado completo de cada rodada, com os erros do próprio medidor. O resumo está no [README](../README.md).

## O que conta como acerto

Estas regras foram escritas antes da primeira execução:

- **Certa:** o agente terminou, todos os testes ocultos passaram, e o lint e os tipos do projeto também.
- **Errada:** qualquer outra coisa, inclusive passar de US$ 3 ou de 45 minutos.
- **Custo por acerto:** o gasto de todas as execuções da variante, com as erradas, dividido pelos acertos.
- **Fora do escopo:** arquivos de código alterados que a tarefa não pedia. É informado, mas não muda a nota.
- Nenhuma execução é repetida nem descartada, e todas aparecem no relatório. A única exceção, criada depois para as [etapas grandes](#etapas-grandes-e-repetidas), é a que a cota do plano corta no meio.

## Qualidade

Passar nos testes não diz se o código ficou bom. O `evals qualidade` conta, no que a mudança trouxe ao código do app: `any`, `catch` que não trata o erro (só comentário conta como vazio) e cor fixa fora do arquivo de cores. Também diz se vieram testes. É uma contagem por texto, sem julgar o resto do código, e não muda a nota. Entrou depois das rodadas `piloto` e `dificeis`, e as execuções delas foram contadas depois.

## Meta do modo leve

Escrita antes da primeira execução dele: acertar as 5 tarefas, custar por acerto até 1,3 vez o `puro` e não quebrar mais regras de qualidade que o `completo`. Se falhar, o resultado sai do mesmo jeito.

## Confirmação do modo leve

Escrita antes de rodar. Duas tarefas novas, de outro app meu (o Pinny), só com `puro` e `leve`, uma execução de cada. O modo leve não mudou depois da rodada `leve`. Meta: acertar as 2, custar por acerto até 1,3 vez o `puro` e não quebrar mais regras de qualidade do que ele. Se falhar, o resultado sai do mesmo jeito.

- `pinny-titulo-inventado`: a IA do iPhone punha no cartão palavras que a pessoa não disse.
- `pinny-prazo-parado`: o prazo do cartão não acompanhava o relógio com a tela aberta.

Além da solução real, conferi que os testes ocultos das duas aceitam uma segunda solução certa, escrita de outro jeito.

## Modo leve com menos revisões

Escrita antes de rodar. O modo leve passou a chamar o revisor menos: importação, comentário, rótulo e nome de tela não contam mais como mudança delicada. São 4 tarefas novas, só com `puro` e `leve`, uma execução de cada, com teto de US$ 6. Meta: acertar as 4, custar por acerto até 1,3 vez o `puro` e não quebrar mais regras de qualidade do que ele. Se falhar, o resultado sai do mesmo jeito, e a regra não será ajustada com base nelas.

- `memory-tempo-da-partida`: o seletor de dificuldade mostrava um tempo que não era o da partida.
- `memory-entrada-acessivel`: o leitor de tela não alcançava o campo e o botão da tela de entrada.
- `marketplace-toque-repetido`: o botão aceitava toque enquanto carregava.
- `marketplace-nome-cortado`: nomes que cabiam inteiros apareciam com reticências.

São correções pequenas, escolhidas porque dá para conferir o comportamento com um teste. Os testes ocultos falham antes, passam com a solução real e aceitam uma segunda solução certa, escrita de outro jeito.

## Etapas grandes e repetidas

Escrita antes de rodar. As 11 tarefas anteriores são pequenas, de apps em React Native e com uma execução de cada. Aqui são 3 etapas inteiras, de projetos meus, e duas delas são de uma API em Python:

- `orion-match-limites`: limite por visitante e por dia, com Redis, privacidade e corpo máximo.
- `orion-match-captcha`: captcha antes da análise, com cada falha tratada do jeito certo.
- `lexi-favoritos-historico`: as abas de favoritos e histórico, do banco à tela.

São duas variantes, `puro` e `completo`, porque o completo é o que o `orion run` escolhe sozinho em etapa com mais de 2 tarefas. Cada tarefa roda 3 vezes em cada uma: 18 execuções, uma volta inteira por vez.

**A pergunta:** em etapa grande, o time de agentes acerta mais, ou acerta gastando menos?

**Metas**, com o resultado publicado do mesmo jeito se falharem:

1. O `completo` acerta pelo menos 2 execuções a mais que o `puro`, nas 9 de cada.
2. O custo por acerto dele é de até 1,3 vez o do `puro`.
3. Ele não quebra mais regras de qualidade do que o `puro`.

O SuperOrion se justifica em etapa grande se cumprir a 1 ou a 2, e também a 3. Se os dois acertarem quase tudo, a meta 1 não tem como ser cumprida, e o que decide é o custo.

**O que muda nas regras, só nesta rodada:** o limite por execução sobe de US$ 3 para US$ 4 nas duas variantes, porque uma etapa grande do modo completo já custou perto de US$ 2,70. E uma execução cortada pela cota do meu plano não diz nada sobre o agente: ela sai da nota e é refeita, com o gasto somado e o número de casos informado. Qualquer outra queda conta como errada.

**Testes ocultos:** falham antes e passam com a solução real. Também aceitam uma segunda solução certa, escrita de outro jeito, e reprovam a real com um defeito colocado de propósito.

**Limites que já conheço:**

- As três etapas foram feitas originalmente com a ajuda de agentes, e as da API com o próprio SuperOrion. O `CLAUDE.md` que as duas variantes leem veio desse processo.
- As soluções são públicas. As buscas na web aparecem no relatório.
- São 9 execuções por variante, em 3 tarefas: uma diferença de 1 acerto pode ser acaso.

## Modo leve nas etapas grandes

Escrita antes de rodar, em 2026-12-26: às 14h02, um minuto antes da primeira execução. O commit das metas veio só depois, junto com o resultado, então o histórico do git não mostra essa ordem. Nas etapas grandes, o `completo` acertou 9 de 9 por 1,32 vez o custo do `puro`. Aqui são as mesmas 3 etapas, 3 vezes cada, só com `leve`: 9 execuções, com teto de US$ 15 e o mesmo limite de US$ 4 por execução. O `puro` e o `completo` vêm da rodada `etapas-grandes`.

**A pergunta:** um agente só, com as verificações do SuperOrion, chega ao mesmo que o time todo gastando menos?

**Metas**, com o resultado publicado do mesmo jeito se falharem:

1. Acertar pelo menos 8 das 9. Uma diferença de 1 acerto pode ser acaso.
2. Custar por acerto até 1,3 vez o `puro`.
3. Não quebrar mais regras de qualidade do que o `puro`, que não quebrou nenhuma.

Se cumprir as três, o modo leve vira candidato a etapa grande, mas a regra do `orion run` só muda depois de confirmar em tarefas novas. Se não cumprir, o completo continua como está.

**Limites que já conheço:** as execuções não são intercaladas com as das outras variantes, e eu já conhecia o resultado delas ao escrever estas metas.

## Agentes por necessidade e tarefas em ordem

Escrita antes de rodar. O modo leve mudou: vale em etapas de até 7 tarefas, faz as tarefas em ordem, chama pesquisador e testador só quando o texto dá motivo, tenta até duas correções e chama o revisor mesmo se elas falharem. Aqui são 3 tarefas novas, de 3 projetos meus, e pela primeira vez o pedido vem como uma lista:

- `orion-match-erros`: todo erro de uma API em Python no mesmo formato, sem vazar dados, e CORS só para o site (5 tarefas).
- `lexi-palavra-sem-resultado`: o card da palavra que o dicionário não encontrou fica apagado e acompanha o detalhe (5 tarefas).
- `pinny-novo-cartao`: a folha de criar cartão, com prazo, histórico, aviso do filtro e notificações (7 tarefas).

São duas variantes, `leve` e `completo`, 3 vezes cada: 18 execuções, uma volta inteira por vez, com o limite de US$ 4 por execução.

**A pergunta:** chamar só os agentes necessários mantém a qualidade do time inteiro, por menos?

**Metas**, com o resultado publicado do mesmo jeito se falharem:

1. O `leve` não acerta menos que o `completo`.
2. Ele não quebra nenhuma regra de qualidade contada.
3. Toda execução dele traz testes da lógica nova.
4. O custo por acerto é pelo menos 20% menor que o do `completo`.
5. O tempo mediano é pelo menos 25% menor.

Se uma das três primeiras falhar, a regra nova não vira o padrão. Ela também não será ajustada com base nestas tarefas.

**Testes ocultos:** falham antes e passam com a solução real. Também aceitam, em cada tarefa, uma segunda solução certa, escrita de outro jeito, e reprovam a real com defeitos colocados de propósito (10, somando as três).

**Limites que já conheço:** as soluções são públicas e foram feitas com a ajuda de agentes. São 9 execuções por variante: 1 acerto de diferença pode ser acaso. E, sem o `puro`, esta rodada não diz nada sobre o Claude Code sozinho.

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

- **menos-revisoes:** as 4 tarefas novas, com `puro` e `leve`, uma execução de cada (US$ 1,31). Os dois acertaram as 4 e não quebraram regra de qualidade contada. O `leve` **cumpriu a meta de custo**: 0,95 vez o `puro`, e o limite era 1,3. Os números estão em `resultados/menos-revisoes/`.

Três cuidados com essa rodada, escritos depois do resultado. As tarefas são menores que as das rodadas anteriores, então 0,95 e 1,35 não se comparam. O revisor não foi chamado em nenhuma, e a regra antiga o chamaria só em `memory-entrada-acessivel`. E a diferença de 5% pode ser acaso. Em `marketplace-toque-repetido`, o projeto não tinha lint nem tipos para rodar naquele commit: a nota vem só dos testes ocultos.

- **etapas-grandes:** as 3 etapas grandes, com `puro` e `completo`, 3 vezes cada (18 execuções, US$ 28,22). Nenhuma foi cortada pela cota.

| Meta | `puro` | `completo` | Cumprida |
| --- | --- | --- | --- |
| Acertar 2 execuções a mais | 7 de 9 | 9 de 9 | sim, no limite |
| Custo por acerto de até 1,3 vez | US$ 1,49 | US$ 1,98 (1,32 vez) | **não** |
| Não quebrar mais regras de qualidade | 0 | 0 | sim |

Pela regra escrita antes, o `completo` se justifica em etapa grande. Quatro cuidados, escritos depois do resultado:

- As 18 execuções passaram em todos os testes ocultos: o comportamento saiu certo nas duas variantes. As 2 erradas do `puro` caíram no lint e, em uma delas, também nos tipos, sempre nos arquivos de teste que ele escreveu. A diferença foi entregar o trabalho pronto.
- Por execução, sem olhar os acertos, o `completo` custou 1,70 vez o `puro` e levou o dobro do tempo (mediana de 12 minutos contra 6).
- São 9 execuções de cada: 2 acertos de diferença ainda podem ser acaso.
- O `leve` não foi medido nesta rodada, e sim na seguinte. Ele também roda lint, tipos e testes no fim, e pode chegar ao mesmo resultado por menos.
- **etapas-grandes-leve:** as mesmas 3 etapas, só com `leve`, 3 vezes cada (9 execuções, US$ 14,02). O teto subiu de US$ 15 para US$ 18 depois da primeira volta, porque o medidor reserva US$ 4 antes de cada execução e a última não caberia. Nenhuma foi cortada pela cota.

| Meta | `puro` | `leve` | `completo` | Cumprida |
| --- | --- | --- | --- | --- |
| Acertar pelo menos 8 das 9 | 7 | 8 | 9 | sim, no limite |
| Custo por acerto de até 1,3 vez | US$ 1,49 | US$ 1,75 (1,17 vez) | US$ 1,98 (1,32 vez) | sim |
| Não quebrar mais regras de qualidade | 0 | 0 | 0 | sim |

O `leve` vira candidato a etapa grande, e a regra do `orion run` só muda depois de confirmar em tarefas novas. Cuidados, escritos depois do resultado:

- As 9 passaram em todos os testes ocultos. A errada caiu nos tipos, num arquivo de teste que o agente escreveu.
- Por execução, sem olhar os acertos, o `leve` custou 1,34 vez o `puro`. O tempo mediano foi de 7 minutos, contra 6 do `puro` e 12 do `completo`.
- O revisor entrou em 7 das 9. Nas outras 2, uma verificação falhou duas vezes, e o modo leve termina sem chamar o revisor quando isso acontece. Uma delas é a errada; na outra, o que falhou foi só a formatação, que não conta na nota.
- 1 acerto de diferença em 9 pode ser acaso: isto não mostra que o `leve` acerta mais que o `puro`, nem menos que o `completo`.

### Agentes por necessidade, o resultado

- **agentes-necessarios:** as 3 tarefas novas, com `leve` e `completo`, 3 vezes cada (18 execuções, US$ 28,18 com a parte cortada). Uma execução do Pinny foi cortada pela cota do plano, saiu da nota e foi refeita.

| Meta | `leve` | `completo` | Cumprida |
| --- | --- | --- | --- |
| Não acertar menos | 9 de 9 | 9 de 9 | sim |
| Nenhuma regra de qualidade quebrada | 0 | 0 | sim |
| Testes da lógica nova em toda execução | 9 de 9 | 9 de 9 | sim |
| Custo por acerto pelo menos 20% menor | US$ 1,42 | US$ 1,53 | **não**: 8% menor |
| Tempo mediano pelo menos 25% menor | 274 s | 335 s | **não**: 18% menor |

**Esta rodada tem duas notas.** Na primeira, em `resultados/agentes-necessarios-nota-original/`, o `leve` acertou 6 de 9 (US$ 2,12 por acerto) e o `completo`, 8 de 9 (US$ 1,72). As 4 erradas caíram no mesmo teste oculto do `pinny-novo-cartao`, que criava dois cartões na mesma folha. No app ela fecha depois do primeiro, e essas soluções travam o botão contra toque duplo, então o segundo cartão nem era gravado. Só vi o erro depois do resultado. O teste agora abre uma folha nova para o segundo cartão, e continua reprovando a solução que não avisa. A nota corrigida, das mesmas execuções, está em `resultados/agentes-necessarios/`.

Pela regra escrita antes, a mudança pode virar o padrão, porque as três metas de qualidade foram cumpridas. Cuidados, escritos depois do resultado:

- A economia foi pequena porque, sem o testador, o Claude principal escreve os testes: ele custou cerca de US$ 10,48 no `leve` e US$ 8,19 no `completo`, onde o testador levou mais US$ 3,58. A divisão por agente é uma estimativa pelos tokens.
- O revisor foi chamado nas 18 execuções. Nenhuma chamou o pesquisador nem buscou na web.
- São 9 execuções de cada: uma diferença de 8% no custo pode ser acaso.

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
