# superorion-evals

A avaliação que fiz do meu orquestrador de agentes de IA: **com o mesmo modelo e a mesma tarefa, o SuperOrion acerta mais, ou gasta menos por acerto, do que o Claude Code sozinho?**

**Português** · [English](README.en.md)

[Estudo de caso do SuperOrion](https://enzofelyx-dev.vercel.app/apps/superorion) · [Método e rodadas em detalhe](docs/metodo.md)

![Python 3.12+](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white) ![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-green)

**Resposta curta:** em tarefas pequenas, não. Os dois acertaram as 11. O SuperOrion quebrou menos regras de qualidade, mas custou mais e não cumpriu a minha meta de custo nas 7 primeiras. Em 4 correções menores, medidas depois, os dois custaram quase o mesmo.

| Em 11 tarefas reais | Claude Code sozinho | SuperOrion, modo leve |
| --- | --- | --- |
| Tarefas certas | 11 | 11 |
| Regras de qualidade quebradas | 2 | 0 |
| Custo por acerto, em 4 correções menores | 1 vez | 0,95 vez (meta: até 1,3) |
| Custo por acerto, nas 7 primeiras tarefas | 1 vez | 1,35 vez (meta: até 1,3) |

As tarefas são diferentes, então [isso não prova que o custo caiu](#o-modo-leve-com-menos-revisões-em-4-tarefas-novas). Foi uma execução por tarefa em cada versão: é um sinal, não uma prova.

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

Uma tarefa está **certa** quando o agente termina e passam todos os testes ocultos, o lint e os tipos que o projeto tiver. Passar de US$ 3 ou de 45 minutos conta como erro. Nenhuma execução é descartada.

## Resultados

### As quatro versões, em 5 tarefas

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

- **As metas vêm antes das execuções.** Elas foram escritas antes de rodar, e o resultado sai mesmo quando é ruim. O custo é publicar três metas não cumpridas.
- **O teste é oculto, e não outro modelo dando nota.** O resultado se repete e não depende de opinião. O custo é preparar e validar um teste por tarefa, com o risco de ele estar errado.
- **O medidor também erra, e isso fica registrado.** Um teste oculto reprovava uma solução válida. Corrigi e guardei as duas notas: [a original](resultados/dificeis-nota-original/relatorio.md) e [a corrigida](resultados/dificeis/relatorio.md).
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
| `tests/` | Mais de 50 testes do próprio medidor |

```bash
uv run pytest && uv run ruff check && uv run mypy
```

## Limites conhecidos

- São 11 tarefas pequenas, todas de apps meus em React Native, com uma execução de cada. O resultado pode ser outro em projetos maiores ou diferentes.
- As soluções são públicas no GitHub, e a busca na web do agente não é bloqueada. O relatório mostra quantas buscas houve em cada execução.
- Os defeitos do revisor foram plantados, não cometidos por um agente, e se mostraram fáceis demais para separar os dois.
- As perguntas da busca ficam fora daqui, porque citam as minhas notas.

## Licença e autor

[MIT](LICENSE). Feito por Enzo Felix, engenheiro de software com foco em IA: [portfólio](https://enzofelyx-dev.vercel.app) · [GitHub](https://github.com/EnzoFelyx) · [LinkedIn](https://www.linkedin.com/in/enzofelyx)

O medidor foi escrito com o Claude Code. O que medir e quanto gastar passou pela minha aprovação antes de cada rodada.
