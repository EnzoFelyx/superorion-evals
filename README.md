# superorion-evals

A avaliação que fiz do meu orquestrador de agentes de IA: **com o mesmo modelo e a mesma tarefa, o SuperOrion acerta mais, ou gasta menos por acerto, do que o Claude Code sozinho?**

**Português** · [English](README.en.md)

[Estudo de caso do SuperOrion](https://enzofelyx-dev.vercel.app/apps/superorion) · [Método e rodadas em detalhe](docs/metodo.md)

![Python 3.12+](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white) ![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-green)

**Resposta curta:** em etapa grande, ele acertou mais, por um custo maior; o modo leve ficou no meio. Em tarefa pequena, os dois acertam tudo.

| Em 3 etapas grandes, 3 vezes cada | Claude Code sozinho | SuperOrion, modo leve | SuperOrion, modo completo |
| --- | --- | --- | --- |
| Execuções certas | 7 de 9 | 8 de 9 (meta: 8) | 9 de 9 (meta: 2 a mais que o Claude Code) |
| Custo por acerto (meta: até 1,3 vez) | US$ 1,49 | US$ 1,75, ou 1,17 vez | US$ 1,98, ou 1,32 vez |
| Tempo mediano | 6 min | 7 min | 12 min |

O comportamento saiu certo nas 27 execuções. O que reprovou 2 do Claude Code sozinho e 1 do modo leve foram os testes que eles mesmos escreveram, com erro de lint ou de tipos. [Detalhes e cuidados](#etapas-grandes-em-3-tarefas-repetidas).

| Em 11 tarefas pequenas | Claude Code sozinho | SuperOrion, modo leve |
| --- | --- | --- |
| Tarefas certas | 11 | 11 |
| Regras de qualidade quebradas | 2 | 0 |
| Custo por acerto, em 4 correções menores | 1 vez | 0,95 vez (meta: até 1,3) |
| Custo por acerto, nas 7 primeiras tarefas | 1 vez | 1,35 vez (meta: até 1,3) |

As tarefas são diferentes, então [isso não prova que o custo caiu](#o-modo-leve-com-menos-revisões-em-4-tarefas-novas). Nas pequenas, foi uma execução por tarefa em cada versão: é um sinal, não uma prova.

O SuperOrion é privado. Aqui ficam as tarefas, o medidor e os resultados, sem o código, as instruções nem as notas dele.

## Como funciona

```mermaid
flowchart LR
  A[Mudança real de um app meu] --> B[Projeto volta ao commit anterior]
  B --> C[Claude Code sozinho]
  B --> D[SuperOrion]
  C --> E[Testes ocultos, lint e tipos]
  D --> E
  E --> F[Nota e custo por acerto]
```

1. Cada tarefa sai do histórico de um projeto meu que já é público.
2. As versões recebem o mesmo pedido, numa cópia limpa e sem o histórico.
3. O medidor aplica as mudanças do agente em outra cópia e roda **testes que ele nunca viu**.

| Versão | O que tem |
| --- | --- |
| `puro` | Claude Code só com a tarefa e as regras do projeto |
| `leve` | SuperOrion com um agente só; o revisor entra apenas em mudança delicada ou grande |
| `completo` | SuperOrion inteiro: agentes, referências, aprendizados e revisor |
| `sem-revisor` | Igual ao completo, menos o revisor |

Uma tarefa está **certa** quando o agente termina e passam todos os testes ocultos, o lint e os tipos que o projeto tiver. Passar do limite de gasto (US$ 3, ou US$ 4 nas rodadas repetidas) ou de 45 minutos conta como erro. Só uma execução saiu da nota: a cota do meu plano a cortou no meio, e ela foi refeita.

## Resultados

### Etapas grandes, em 3 tarefas repetidas

São etapas inteiras de projetos meus: os limites de uso e o captcha de uma API em Python, e as abas de favoritos e histórico de um app em React Native. Cada uma rodou 3 vezes em cada versão.

| Tarefa | `puro` | `leve` | `completo` |
| --- | --- | --- | --- |
| `orion-match-limites` | 3 de 3, US$ 1,48 | 3 de 3, US$ 1,68 | 3 de 3, US$ 2,20 |
| `orion-match-captcha` | 2 de 3, US$ 1,09 | 3 de 3, US$ 1,25 | 3 de 3, US$ 1,34 |
| `lexi-favoritos-historico` | 2 de 3, US$ 1,91 | 2 de 3, US$ 2,60 | 3 de 3, US$ 2,38 |

O valor é o custo por acerto. O `completo` **cumpriu** a meta de 2 acertos a mais, no limite, e **não** a de custo: deu 1,32 vez. O `leve`, medido depois, **cumpriu** as dele: pelo menos 8 certas, também no limite, e até 1,3 vez o custo. Ninguém quebrou regra de qualidade.

Três cuidados: 1 ou 2 acertos de diferença em 9 ainda podem ser acaso. Sem olhar os acertos, o `completo` custou 1,70 vez o `puro`, e o `leve`, 1,34 vez. E o `leve` só viraria padrão em etapa grande depois de confirmar em tarefas novas, o que fiz na rodada abaixo.

### Só os agentes necessários, em 3 tarefas novas

Depois disso, o `leve` passou a valer em etapas de até 7 tarefas, feitas em ordem, e a chamar pesquisador e testador só quando o pedido dá motivo. Medi contra o `completo` em 3 pedidos novos, em lista, 3 vezes cada.

| Meta | `leve` | `completo` | Cumprida |
| --- | --- | --- | --- |
| Não acertar menos | 9 de 9 | 9 de 9 | sim |
| Nenhuma regra de qualidade quebrada | 0 | 0 | sim |
| Testes em toda execução | 9 de 9 | 9 de 9 | sim |
| Custo por acerto 20% menor | US$ 1,42 | US$ 1,53 | **não**: 8% menor |
| Tempo mediano 25% menor | 274 s | 335 s | **não**: 18% menor |

A qualidade se manteve, e a economia foi menor do que eu esperava. Com 9 execuções de cada, uma diferença de 8% pode ser acaso.

A primeira nota foi outra: 6 de 9 contra 8 de 9. Um teste oculto meu reprovava quem trava o botão contra toque duplo. Corrigi o teste e guardei [as duas notas](docs/metodo.md#agentes-por-necessidade-o-resultado).

### As quatro versões, em 5 tarefas pequenas

| Versão | Acertos | Custo por acerto | Contra o `puro` | Regras quebradas |
| --- | --- | --- | --- | --- |
| `puro` | 5 de 5 | US$ 0,244 | 1,00 vez | 2 |
| `leve` | 5 de 5 | US$ 0,324 | 1,33 vez | 0 |
| `sem-revisor` | 5 de 5 | US$ 0,463 | 1,89 vez | 0 |
| `completo` | 5 de 5 | US$ 0,550 | 2,25 vezes | 0 |

O modo leve nasceu depois das primeiras rodadas, porque o completo custava mais que o dobro para acertar o mesmo. Para conferir, usei 2 tarefas novas, de outro app, sem mudar nada nele: 2 de 2 certas, por 1,37 vez o custo.

### O modo leve com menos revisões, em 4 tarefas novas

Depois dessas rodadas, o modo leve passou a chamar o revisor só quando a mudança mexe de verdade em login, permissão, pagamento ou dados, e não quando só cita um nome. Medi em 4 correções novas, sem usar as 7 anteriores.

| Versão | Acertos | Custo por acerto | Contra o `puro` | Regras quebradas |
| --- | --- | --- | --- | --- |
| `puro` | 4 de 4 | US$ 0,17 | 1,00 vez | 0 |
| `leve` | 4 de 4 | US$ 0,16 | 0,95 vez | 0 |

A meta de até 1,3 vez foi **cumprida**, mas isso **não prova que o custo caiu de 1,35 para 0,95 vez**. Estas tarefas são menores, o revisor não foi chamado em nenhuma e, com a regra antiga, seria chamado em uma. O que dá para dizer: em correção pequena sem revisor, os dois custam quase o mesmo.

### O agente revisor, em 20 mudanças

Plantei um defeito em 14 mudanças e deixei 6 como estavam. Comparei o revisor do SuperOrion com um pedido simples de revisão ao Claude Code.

| Meta | Revisor | Pedido simples | Cumprida |
| --- | --- | --- | --- |
| Achar 10 dos 14 defeitos | 14 | 14 | sim |
| Alarme falso em até 2 das 6 mudanças | 1 | 1 | sim |
| Achar 2 a mais que o pedido simples | empate | empate | **não** |

### A busca de aprendizados, em 20 perguntas novas

A nota certa chegou ao agente em 8 de 14 perguntas. A meta era 11: **não cumprida**. Nas outras 6, que não tinham resposta, a busca não trouxe nada, como devia.

## Decisões técnicas

- **As metas vêm antes das execuções.** Elas foram escritas antes de rodar, e o resultado sai mesmo quando é ruim. O custo é publicar quatro metas não cumpridas.
- **O teste é oculto, e não outro modelo dando nota.** O resultado se repete e não depende de opinião. O custo é preparar e validar um teste por tarefa, com o risco de ele estar errado.
- **O medidor também erra, e isso fica registrado.** Um teste oculto reprovava uma solução válida. Corrigi e guardei as duas notas: [a original](resultados/dificeis-nota-original/relatorio.md) e [a corrigida](resultados/dificeis/relatorio.md). Aconteceu de novo na rodada [`agentes-necessarios`](#só-os-agentes-necessários-em-3-tarefas-novas).
- **Existe um teto de gasto.** O `rodar` para antes de uma execução que poderia passar do teto e depois continua de onde parou.

## Como rodar

Precisa de [uv](https://docs.astral.sh/uv/), Node 22 ou mais novo e git.

```bash
uv sync
uv run evals validar              # os testes ocultos falham antes e passam com a solução real
uv run evals revisoes validar     # os defeitos plantados escapam do lint, dos tipos e dos testes do projeto
```

Esses comandos não gastam tokens. Os `rodar` gastam, e pedem o SuperOrion instalado:

```bash
uv run evals rodar piloto --teto 10
uv run evals medir piloto         # dá as notas e escreve resultados/piloto/
uv run evals qualidade piloto     # conta as regras de qualidade quebradas
```

**Atenção:** o `medir` executa o código que o agente escreveu, fora de sandbox.

## Estrutura

| Pasta | O que tem |
| --- | --- |
| `tarefas/` | O pedido que o agente recebe, o que só o medidor sabe e os testes ocultos |
| `revisoes/` | As 20 mudanças usadas para medir o revisor |
| `src/superorion_evals/` | O medidor, em Python com tipos estritos e sem dependências |
| `resultados/` | As notas e os relatórios de cada rodada |
| `tests/` | Mais de 70 testes do próprio medidor |

```bash
uv run pytest && uv run ruff check && uv run mypy
```

## Limites conhecidos

- São 17 tarefas, todas de projetos meus: 14 em React Native e 3 em Python. As 11 pequenas rodaram uma vez em cada versão, e as outras 6, 3 vezes. O resultado pode ser outro em projetos diferentes.
- As etapas grandes foram feitas originalmente com a ajuda de agentes, e as da API, com o próprio SuperOrion.
- As soluções são públicas no GitHub, e a busca na web do agente não é bloqueada. O relatório mostra quantas buscas houve em cada execução.
- Os defeitos do revisor foram plantados, não cometidos por um agente, e se mostraram fáceis demais para separar os dois.
- As perguntas da busca ficam fora daqui, porque citam as minhas notas.

## Licença e autor

[MIT](LICENSE). Feito por Enzo Felix, engenheiro de software com foco em IA: [portfólio](https://enzofelyx-dev.vercel.app) · [GitHub](https://github.com/EnzoFelyx) · [LinkedIn](https://www.linkedin.com/in/enzofelyx)

O medidor foi escrito com o Claude Code. O que medir e quanto gastar passou pela minha aprovação antes de cada rodada.
