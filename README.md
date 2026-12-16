# Chess Metrics

Painel local de estatísticas e análise de xadrez para contas do **chess.com**.
Roda na sua máquina, sem login e sem servidor externo: um Flask pequeno guarda as
partidas em SQLite e a análise acontece no navegador, com **Stockfish em
WebAssembly**.

> Projeto pessoal e de código aberto. Nenhum dado sai do computador, com exceção
> das chamadas à API pública do chess.com e, no explorador de aberturas, à API
> pública do Lichess.

---

## Funcionalidades

| Área | O que faz |
| --- | --- |
| **Profile** | Resumo da conta, ratings por modalidade, melhores vitórias, aberturas de brancas e defesas de pretas |
| **Dashboard** | Desempenho por cor, por controle de tempo, por horário do dia, como você perde e linha do tempo de atividade |
| **Openings** | Famílias e variantes mais jogadas, árvore de aberturas e explorador de continuações de mestres |
| **Study & Training** | Linhas principais das aberturas com tabuleiro de estudo e treino a partir de qualquer posição |
| **Board** | Tabuleiro livre com análise do Stockfish, múltiplas linhas, setas do melhor lance e setas próprias (botão direito) |
| **Puzzles** | Puzzles da base aberta do Lichess, com filtro de dificuldade e tema, modo normal (3 vidas) e **Puzzle Rush** cronometrado |
| **Analyze Game** | Revisão completa de uma partida: precisão por cor, classificação de cada lance (de *Brilliant* a *Blunder*), gráfico de avaliação, tempo gasto por lance e variantes "e se" sobre o replay |
| **Aparência** | 11 conjuntos de peças, 11 temas de tabuleiro, modo escuro e sons de tabuleiro |

## Instalação

Pré-requisitos: **Python 3.12** (3.11 também serve) e um navegador atual com
suporte a WebAssembly.

```bash
git clone <url-do-repositorio>
cd chess_stats
py -m pip install -r requirements.txt
```

No Linux ou macOS, troque `py` por `python3`.

### Base de puzzles (opcional)

As abas de puzzles precisam de um `puzzles.db`. Ele é gerado a partir da base
pública do Lichess (CC0):

1. Baixe `lichess_db_puzzle.csv.zst` em <https://database.lichess.org/#puzzles>.
2. Instale o leitor de `.zst` e importe:

```bash
py -m pip install zstandard

# amostra equilibrada por faixa de rating (~10 MB em disco)
py scripts/importar_puzzles.py --csv-zst caminho/lichess_db_puzzle.csv.zst

# ou a base inteira (~1,5 GB em disco), trocando o banco com backup automático
py scripts/importar_puzzles.py --csv-zst caminho/lichess_db_puzzle.csv.zst --todos --trocar
```

O script nunca escreve em `chess.db` e sempre grava num arquivo temporário antes
de substituir o banco em uso.

### Base de aberturas (opcional)

A classificação *Book move* fica muito melhor com a base de aberturas do Lichess
(CC0, 3.865 linhas). Sem ela o app usa um mini book embutido, com as linhas
principais até cerca do sexto lance.

```bash
py scripts/importar_aberturas.py --baixar
```

Gera `aberturas.db` (~2 MB), consultado somente leitura. O app também cria
sozinho um `analises.db`, onde guarda as análises já feitas (chave: partida +
configuração do motor) para reabrir uma revisão sem rodar o Stockfish de novo.

## Como rodar

```bash
py app.py
```

Abra <http://localhost:5000>, informe seu usuário do chess.com e clique em
**Load my games**. A primeira sincronização baixa o histórico pela API pública do
chess.com e pode levar alguns minutos; as seguintes só pegam o que falta.

Rotas úteis:

- `/` — aplicação completa
- `/review/` — tela dedicada de revisão de partidas
- `/review/<id>` — revisão direta de uma partida do chess.com

Variáveis de ambiente opcionais: `CHESS_DB` e `PUZZLES_DB` apontam para outros
arquivos de banco.

## Testes

```bash
py -m pip install -r requirements-dev.txt
py -m pytest tests/ -q
py -m ruff check app.py
```

Os testes usam sempre um banco temporário; nunca tocam no seu `chess.db`.

## Stack

- **Backend:** Flask 3 + SQLite (apenas biblioteca padrão para acesso a dados)
- **Motor:** Stockfish compilado para WebAssembly, rodando em Web Workers
- **Xadrez no cliente:** chess.js (regras, SAN/FEN e PGN)
- **Gráficos:** Chart.js
- **Animações:** GSAP
- **Frontend:** HTML, CSS e JavaScript sem framework

## Créditos

- **Puzzles e fórmula de precisão:** [Lichess](https://lichess.org) — base de
  puzzles em CC0 e o cálculo de *accuracy* publicado pelo projeto lila (MIT)
- **Base de aberturas:** [lichess-org/chess-openings](https://github.com/lichess-org/chess-openings)
  (CC0 1.0 — domínio público)
- **Motor:** [Stockfish](https://stockfishchess.org) (GPL-3.0)
- **Regras no cliente:** [chess.js](https://github.com/jhlywa/chess.js) (BSD-2-Clause)
- **Gráficos:** [Chart.js](https://www.chartjs.org) (MIT)
- **Animações:** [GSAP](https://gsap.com) (licença padrão da GreenSock)
- **Peças:** cburnett, de Colin M. L. Burnett (CC BY-SA 3.0); os demais conjuntos
  estão creditados em `static/img/pieces/README.md`
- **Sons:** conjunto `sfx` do lila (AGPL-3.0+) e material próprio; detalhes em
  `static/sounds/README.md`
- **Dados das partidas:** API pública do chess.com

O *rating estimado* mostrado na revisão é uma aproximação derivada de dados
públicos sobre precisão e Elo, não uma medida oficial. Numa verificação com 19
partidas analisadas nesta máquina (38 observações, profundidade 16) ele errou o
rating real em cerca de **765 pontos** em média — por isso a tela mostra a margem
ao lado do número e sempre o marca como estimado.

## Licença

[MIT](LICENSE).
