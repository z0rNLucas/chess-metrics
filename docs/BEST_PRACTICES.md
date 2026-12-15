# Padrões de Engenharia — chess-dashboard

Documento **vivo**. Todo agente (código, teste, prompt) lê este arquivo antes de começar
e escreve nele antes de terminar. Regra nova só entra depois de um erro real, de uma
decisão de arquitetura ou de uma revisão. Nada de teoria sem exemplo do projeto.

Versão: 0.1 · Última atualização: 2026-12-04

---

## 1. Princípios

1. **KISS** — a solução mais simples que resolve. Sem abstração para um caso futuro.
2. **YAGNI** — não implementar o que ninguém pediu.
3. **Uma responsabilidade por função** — se o nome precisa de "e", divida.
4. **Falhe alto e cedo** — erro silencioso é pior que erro visível.
5. **DRY com critério** — repetir 2 linhas é melhor que acoplar 2 módulos.
6. **Dado externo é hostil** — tudo vindo do chess.com, do usuário ou do banco é validado.
7. **Deixe o código mais fácil de apagar do que de entender errado.**

## 2. Python e PEP 8

- PEP 8 sempre; `black` (linha 100) + `ruff` (ou `flake8`) antes de entregar.
- `snake_case` funções/variáveis, `PascalCase` classes, `UPPER_CASE` constantes de módulo.
- Imports: stdlib, terceiros, locais — separados, sem `*`, sem import dentro de função.
- Nada de número mágico: `SECONDS_PER_DAY = 86400`, `RETRY_BACKOFF_BASE = 2`.
- Type hints nas funções de lógica (`def pct(part: int, total: int) -> float:`).
- Docstring de uma linha quando o "porquê" não é óbvio; nunca docstring que repete o nome.
- Função com mais de ~40 linhas ou 4 níveis de indentação: divida.
- Sem `except Exception` genérico em regra de negócio — capture o que sabe tratar.
- Não use `print` para diagnóstico persistente; use `logging`.
- `if __name__ == "__main__":` obrigatório em todo script executável.

## 3. Estrutura do projeto

Estado atual: `app.py`, `index.html`, `chess.db` na raiz. Alvo incremental, sem
reescrever tudo de uma vez:

```
files/
  app.py                 # rotas Flask finas
  chess_api.py           # cliente da API chess.com (retry, timeout, cache)
  storage.py             # conexão e queries SQLite
  metrics.py             # agregações e insights (funções puras = testáveis)
  static/index.html      # UI
  tests/                 # pytest
  docs/
  requirements.txt
  .gitignore             # chess.db, __pycache__, .venv
```

Regra: cada extração só acontece junto com um teste. Se não tem teste, não mova.

## 4. Banco de dados (SQLite)

- Toda query com dado variável usa parâmetro (`?`), nunca f-string. SQL injection não é opcional.
- Transação explícita e `commit()` no fim de bloco; nada de commit por linha.
- `PRAGMA journal_mode=WAL` e `PRAGMA busy_timeout=30000` na conexão.
- Índice para toda coluna usada em `WHERE`/`ORDER BY` frequente (`user`, `end_time`, `time_class`).
- Migração de schema via `PRAGMA user_version` + lista de passos idempotentes. Nunca `DROP` sem backup.
- O `.db` não vai para o git.

## 5. API e rede

- Códigos HTTP corretos: 400 entrada inválida, 404 não encontrado, 422 regra de negócio, 502 falha de terceiro.
- Validar e normalizar entrada na borda (`user` em minúsculas, `days` com faixa permitida).
- Timeout sempre; retry com backoff exponencial + jitter só para 429/5xx e no máximo 3-4 tentativas.
- Respeitar `Retry-After` quando vier.
- Não devolver `str(e)` de exceção interna ao cliente em produção; log completo, mensagem curta.
- Cache em memória ou tabela para resposta que muda pouco (perfil, arquivos de mês fechado).

## 6. Erros e logs

- Log com contexto (`user`, `month`, `url`), nível adequado, sem dados sensíveis.
- Exceção esperada vira resposta de negócio; inesperada vira 500 + log.
- Erro do usuário diz o que fazer, não o que quebrou internamente.

## 7. Frontend

- Nunca `innerHTML` com dado que vem da API sem escape; prefira `textContent`/`createElement`
  ou um escape explícito. Nome de abertura e username são entrada de terceiro.
- Estado de UI: carregando, vazio, erro. Todo `fetch` tem `catch` visível ao usuário.
- Acessibilidade: `label`/`aria-label`, foco visível, contraste, navegação por teclado na tabela ordenável.
- Dependência de CDN (Chart.js, fontes) é ponto único de falha: documente ou sirva local.
- Sem lógica de negócio duplicada no JS: cálculo mora no backend, o JS só desenha.

## 8. Testes

- `pytest` + `pytest-cov`. Funções puras (`pct`, `outcome`, `opening_name`, `insights`) = teste de unidade obrigatório.
- API: `app.test_client()` com banco temporário (`tmp_path`), nunca o `chess.db` real.
- Rede: `requests` sempre mockado nos testes; teste real é manual e identificado.
- Casos de borda obrigatórios: zero partidas, divisão por zero, mês vazio, username inexistente, dado faltando no JSON.
- Cobertura mínima acordada: 80% em `metrics`/`storage`; não persiga 100% em rota fina.
- Um bug corrigido vira um teste que falharia antes da correção.

## 9. Segurança e segredos

- Nenhuma chave, token ou senha no código, no `.db` ou nos docs. Use variável de ambiente.
- Nome de usuário e URL são dados públicos; ainda assim, nunca renderize HTML cru.
- Dependências fixadas em `requirements.txt`; atualize com `pip-audit` no ciclo.

## 10. Git e revisão

- `git init` no projeto; commit pequeno, mensagem no imperativo (`fix: corrige divisão por zero em pct`).
- Um commit = uma intenção. Não misture refactor com feature.
- Antes de "pronto": `ruff check`, `pytest`, app sobe e responde `/api/data`.
- Revisão por par: quem escreveu não aprova sozinho.

## 11. Checklist antes de entregar

- [ ] `ruff`/`black` sem erro
- [ ] `pytest` verde e sem `skip` novo sem justificativa
- [ ] entrada validada e erro com mensagem útil
- [ ] nenhum `print` de debug, nenhum segredo, nenhum `chess.db` commitado
- [ ] UI com estado de carregando/vazio/erro
- [ ] documentação e este arquivo atualizados
- [ ] testado com usuário real `z0rnlucas` quando o fluxo toca a API

## 12. Registro de aprendizados (log evolutivo)

Formato fixo. Toda falha encontrada em teste, revisão ou produção entra aqui **no mesmo dia**,
com a regra que ela gera. É a memória do time: prompt, código e teste leem esta seção.

```
### AAAA-MM-DD — título curto
- Contexto: onde aconteceu (arquivo, fluxo, teste)
- Sintoma: o que se viu
- Causa raiz: por que aconteceu
- Correção: o que foi feito
- Regra criada: bullet objetivo (vira item nas seções acima, se for geral)
- Prevenção: teste/checagem que impede a repetição
```

### 2026-12-04 — baseline do projeto
- Contexto: primeira leitura de `app.py` e `index.html`
- Sintoma: `innerHTML` com nome de abertura e `str(e)` devolvido ao cliente
- Causa raiz: projeto nasceu como protótipo de arquivo único
- Correção: registrado como item prioritário para o primeiro ciclo
- Regra criada: seção 7 (escape de dado externo) e seção 5 (erro interno não vaza)
- Prevenção: teste de API que verifica o formato do erro

### 2026-12-04 — Prompt 1: escape de dados externos (XSS)
- Contexto: `index.html` injetava `opening.name` e `insights` via `innerHTML` com dados do PGN do chess.com (hostis).
- Sintoma: um nome de abertura ou insight com `"><img src=x onerror=alert(1)>` executaria JS no navegador.
- Causa raiz: interpolação direta de dados de terceiro em markup.
- Correção: criada `escapeHtml()` cobrindo `& < > " '`; `renderOpenings()` e `#tips` usam `document.createElement` + `textContent`; `setStatus` continua o único caminho de mensagens de erro; ordenação por delegação de evento em `#ops th.sort`.
- Regra criada: nunca interpolar dado externo em `innerHTML`; prefira `textContent`/`createElement` ou escape explícito em toda interpolação.
- Prevenção: `tests/test_frontend_security.py` falha se `innerHTML` conter `${` com `o.name`, `t}`, `j.` ou `error`.

### 2026-12-04 — Prompt 2: validação de entrada e erros HTTP
- Contexto: `/api/data` fazia `int(days)` sem try, aceitava `user` vazio e com `/`, e o `errorhandler(Exception)` devolvia `str(e)` e transformava 404 em 500.
- Sintoma: dias não numéricos viravam 500; JSON inválido do chess.com virava 404 "usuário não encontrado"; detalhes internos vazavam ao cliente.
- Causa raiz: falta de validação na borda e handler de exceção genérico demais.
- Correção: `USER_RE` (`^[a-z0-9_-]{1,50}$`) aplicado em /api/sync e /api/data; `days` 0-3650; `time_class` restrito; `UserNotFound` só no 404 de arquivos; `HTTPException` devolve `jsonify(error=e.description), e.code`; `Exception` loga traceback e responde 500 genérico; JSON inválido → 502 "Resposta inválida do chess.com"; `DB` via `CHESS_DB` e `init()` movido para `__main__`.
- Regra criada: validar e normalizar entrada na borda; nunca devolver `str(e)` nem classe de exceção ao cliente; 422/502 para falhas de terceiro, nunca 404.
- Prevenção: `tests/test_api_errors.py` cobre days inválido, user ausente/ínválido, time_class inválido, rota inexistente (404 JSON), exceção interna (500 sem detalhe) e sync com usuário inexistente (404) / JSON inválido (502).

### 2026-12-04 — Prompt 3: conexões, WAL, índices e transação SQLite
- Contexto: `db()` não fechava a conexão (cada request deixava uma aberta); banco em `delete` sem índices de filtro; `sync()` segurava transação aberta durante chamadas de rede.
- Sintoma: conexões penduradas por request; sem WAL; `EXPLAIN QUERY PLAN` não usava índice; rede com transação aberta no OneDrive.
- Causa raiz: `sqlite3.Connection` usado sem `close()`; falta de `journal_mode=WAL` e índices; rede dentro de `with db()`.
- Correção: `db()` é gerenciador de contexto (`contextlib.contextmanager`) que fecha no `finally` (commit/rollback); toda conexão roda `PRAGMA busy_timeout=30000`; `init()` ativa `journal_mode=WAL` e migra idempotente para `user_version=1` com `idx_games_user_end_time` e `idx_games_user_time_class_end_time`; `sync()` lê `months`, fecha, faz rede fora da conexão e grava mês a mês em conexão curta.
- Regra criada: nenhuma chamada de rede com conexão SQLite aberta; toda conexão fecha de forma determinística; migração de schema via `PRAGMA user_version` + passos idempotentes.
- Prevenção: `tests/test_db.py` verifica fechamento (`ProgrammingError`), WAL, `busy_timeout=30000`, índices, `EXPLAIN QUERY PLAN` e que `requests.get` não é chamado com banco aberto.

### 2026-12-04 — Prompt 4: sync resiliente e payload hostil
- Contexto: `get()` tentava 4 vezes com espera fixa e sem `Retry-After`; `sync()` acessava campos sem validar (KeyError → 500); `g.json()` inválido virava 404 "usuário não encontrado" pelo `except ValueError`; sync mantinha transação aberta durante a rede.
- Sintoma: erro de terceiro (JSON inválido, 429/5xx, timeout) classificados como usuário inexistente ou derrubavam o endpoint.
- Causa raiz: falta de retry com backoff/jitter, validação de payload e mapeamento correto de exceções de rede.
- Correção: `get()` com até 4 tentativas em 429/5xx/timeout/conexão, `Retry-After` (segundos ou data HTTP) limitado a 30 s, backoff exponencial base 2 + jitter (teto 30 s) e log sem dados sensíveis; `ChessAPIError` para JSON inválido e chaves ausentes (`archives`/`games`); `sync()` valida cada partida (url, end_time int, time_class, white/black.username, result do jogador), conta `skipped`, ignora regras != chess sem erro, determina o jogador comparando usernames (não assume pretas); retorna {"added","skipped","months"}; cache em memória do mês atual com TTL 60 s, ignorado com ?force=1; rede sempre fora de conexão SQLite aberta.
- Regra criada: `api_sync` mapeia UserNotFound→404, ChessAPIError/JSON inválido→502 "Resposta inválida do chess.com.", RequestException→502 "Falha ao falar com o chess.com."; nunca devolver str(e) nem classificar falha de terceiro como 404.
- Prevenção: `tests/test_sync.py` cobre 429 com Retry-After (espera 1 s), 500→200, JSON inválido (502, nunca 404), partida sem end_time (skipped), sem username correspondente (skipped), arquivos 404 (404), banco temporário e force=1.

### 2026-12-04 — Prompt 5: acessibilidade e estados de UI
- Contexto: `<th>` não focáveis/sem `aria-sort`; botões de período sem `aria-pressed`; `#status` sem `aria-live`; Chart.js quebrando o restante da tela; comparador instável.
- Sintoma: navegação por teclado quebrada; leitores de tela sem anuncios; falha do CDN do Chart.js impede tabela e insights.
- Causa raiz: markup sem semântica de UI e renderização sequencial sem proteção contra falha do gráfico.
- Correção: `<button>` dentro dos `<th>` ordenáveis com `aria-sort`; grupo de período `role="group"`/`aria-label`/`aria-pressed`; `#status` `role="status"`/`aria-live="polite"`; `setLoading()` com `aria-busy` e try/finally; estado vazio único; erro de fetch mantém conteúdo; canvas em `role="img"` e Chart.js em try/catch; comparador com `localeCompare("pt-BR")` e desempate por nome.
- Regra criada: toda ação de UI deve ser operável por teclado e anunciada; falha de dependência externa (CDN) nunca bloqueia o restante da tela.
- Prevenção: o teste estático `tests/test_frontend_security.py` continua verde; critérios manuais de teclado e Chart.js bloqueado listados no PROMPTS.md.

### 2026-12-04 — Prompt 6: painel por cor e modalidade
- Contexto: `/api/data` só tinha totais em `summary`; informações por cor existiam só em texto de `insights`.
- Sintoma: não havia dados estruturados por cor/modalidade nem rating por período.
- Causa raiz: agregações só para o total geral.
- Correção: função pura `stats(rows)` (games/wins/draws/losses/wr) reusada para totais e por cor; `by_time_class` com `rating.first/current/delta` (primeiro e último rating do período, delta = diferença, 0 com um ponto); modalidades desconhecidas preservadas como chaves extras; zero partidas → stats zerados e rating null/null/null (sem ZeroDivisionError).
- Regra criada: funções puras de agregação são testáveis e reusadas; não duplicar contagem de totais.
- Prevenção: `tests/test_metrics.py` cobre stats (zero/vitórias/derrotas/mistura), soma de by_color e by_time_class igual a summary.games, zero partidas sem divisão por zero, e rating.delta correto.

### 2026-12-04 — Prompt 7: derrotas por tempo e motivo
- Contexto: só havia um insight textual de timeout; não havia detalhamento estruturado de derrotas.
- Sintoma: não havia tabela de derrotas por código de término nem por modalidade.
- Causa raiz: agregações só para o total geral e insights textuais.
- Correção: `termination_label(code)` com mapa fixo (qualquer outro → "Outro"); `losses_by_code` (apenas derrotas, códigos desconhecidos agrupados num único item code="other"/label="Outro", ordenado por n desc e depois label, pct com uma casa decimal); `losses_by_time_class` sempre com as quatro modalidades + extras, {n,pct}; soma das n igual a summary.losses; zero derrotas → lista vazia e modalidades zeradas (sem ZeroDivisionError).
- Regra criada: códigos de término desconhecidos são agrupados explicitamente em "Outro" em vez de sumir.
- Prevenção: `tests/test_losses.py` cobre mapa de códigos, contagem só de derrotas, soma igual a summary.losses, zero derrotas, código desconhecido em "Outro" e modalidade desconhecida preservada.

### 2026-12-04 — Prompt 8: filtro por oponente, migração e backfill explícito
- Contexto: `games` não guardava oponente; meses fechados já estavam em `months`, então só adicionar a coluna deixaria histórico com `opponent = NULL`.
- Sintoma: backfill inicial usava `me["code"]` (campo inexistente no jogador; quebraria com `KeyError`) e gravava `result` cru (`resigned`) em vez do normalizado (`loss`), o que derrubaria a agregação de aberturas.
- Causa raiz: `sync()` reusou o objeto do jogador como se fosse a partida; o código de término mora em `white/black.result`, e `result` no banco é o outcome normalizado (`win/draw/loss`).
- Correção: `init()` migra idempotente para `user_version=2` (colunas `opponent`/`opponent_rating` + índice) **sem** limpar `months`; backfill é ação explícita `GET /api/sync?backfill=1`, que rebaixa os meses, faz `INSERT OR IGNORE` e `UPDATE` nas existentes contando `updated`. Backup `chess.db.bak-*` antes da migração real; resultado: 2.888 atualizadas, 0 duplicadas, 0 oponentes nulos.
- Regra criada: migração nunca apaga controle de sync nem rebaixa histórico sem pedido explícito; `UPDATE` de backfill grava o mesmo formato do `INSERT` (outcome normalizado em `result`, código cru em `code`).
- Prevenção: `tests/test_migration.py` (v1→v2, idempotência, linhas preservadas, `months` preservado) e `tests/test_opponents.py` (backfill com resultado cru vira outcome, sem backfill não atualiza, sem duplicar).

### 2026-12-04 — pacote de prompts do ciclo (G1)
- Contexto: leitura de `app.py`, `index.html`, `chess.db` e docs para montar o pacote de prompts
- Sintoma: XSS em `innerHTML`, 404 virando 500, JSON inválido virando "usuário não encontrado", conexão SQLite não fechada, sync sem `Retry-After`, UI sem acessibilidade, oponente não armazenado
- Causa raiz: protótipo de arquivo único, sem testes nem migração versionada
- Correção: 8 prompts executáveis em `docs/PROMPTS.md`, com critérios de aceite, escopo e ordem por impacto/esforço
- Regra criada: prompt de código só entra no G1 com caminho absoluto, requisito verificável e critério que o testador consegue reproduzir
- Prevenção: cada prompt exige teste ou passo manual com evidência; o log do ciclo de código registra o aprendizado da correção

---

### 2026-12-05 — regressão de renderização do dashboard
- Contexto: após a entrega de segurança do frontend, a tela passou a falhar com `escapeHtml is not defined` e os gráficos deixaram de preencher.
- Causa raiz: funções auxiliares de frontend (`escapeHtml()` e `li()`) foram referenciadas após uma alteração, mas não estavam presentes no arquivo final.
- Correção: funções restauradas antes do primeiro uso, com escape de `&`, `<`, `>`, aspas simples e duplas; o item de insight volta a ser criado com `textContent`.
- Regra criada: toda função chamada pelo fluxo inicial da página deve ter teste de presença e o dashboard deve ser aberto com dados reais antes de marcar uma entrega como concluída.
- Prevenção: validação manual automatizada no navegador com `z0rnlucas`: resumo, 25 aberturas, insights, métricas e tabelas renderizados; 48 testes de backend/frontend aprovados.

### 2026-12-05 — filtros independentes para gráfico e estado vazio
- Contexto: os filtros gerais do painel também controlavam o gráfico, o que deixava semanal e quinzenal sem explicação quando não havia partidas recentes.
- Causa raiz: uma única consulta de dados atendia todas as áreas; série vazia ainda criava um Chart.js sem conteúdo útil.
- Correção: filtros próprios de período (7, 15, 30, 90, 365 dias ou histórico) e modalidade (todas, rápidas, blitz, bullet, diárias); consulta separada para o gráfico; estado vazio explícito e destruição do gráfico anterior antes de renderizar outro.
- Regra criada: visualizações devem ter seus filtros declarados no próprio contexto e diferenciar “não há dados” de erro de carregamento.
- Prevenção: teste estático garante a presença dos controles e do estado vazio; navegação com `z0rnlucas` valida Blitz no histórico e 7 dias sem dados.

## 13. Changelog deste documento

| Versão | Data | Mudança |
|---|---|---|
| 0.1 | 2026-12-04 | criação: princípios, PEP 8, banco, API, frontend, testes, log evolutivo |
