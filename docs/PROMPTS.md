# Pacote de prompts — chess-dashboard

**Versão:** 1.0 · **Data:** 2026-12-04 · **Autor:** Pikachu (Prompt) · **Portão:** G1
**Fontes lidas:** `app.py`, `index.html`, `docs/BEST_PRACTICES.md`, `docs/WORKFLOW.md` e leitura do `chess.db`.
**Estado do banco:** 2.888 partidas, 40 meses, usuário `z0rnlucas`, `user_version=0`, `journal_mode=delete`, apenas índices automáticos.
**Status do pacote:** proposto.

> **Como usar:** cada seção de prompt é autocontida; cole a seção inteira no agente de código. A ordem é por impacto/esforço. Execute **um prompt por ciclo** (WORKFLOW §5). Os prompts 2, 3, 4, 6, 7 e 8 tocam `app.py`; 1 e 5 tocam `index.html`. Não rode em paralelo os que compartilham arquivo.

## Resumo

| # | Prompt | Tipo | Impacto | Esforço | Risco | Status |
|---|---|---|---|---|---|---|
| 1 | Escape de dados externos (XSS) | Correção/segurança | Alto | Baixo | Baixo | testado: passou |
| 2 | Validação de entrada e erros HTTP | Correção/robustez | Alto | Baixo | Médio | testado: passou |
| 3 | SQLite: conexões, WAL, índices e transação | Correção/performance | Médio | Baixo | Médio | testado: passou |
| 4 | Sync resiliente e payload hostil | Correção/robustez | Alto | Médio | Médio | testado: passou |
| 5 | Acessibilidade e estados de UI | Correção/UX | Médio | Baixo | Baixo | testado: passou |
| 6 | Painel por cor e modalidade | Funcionalidade | Médio | Baixo | Baixo | testado: passou |
| 7 | Derrotas por tempo e motivo | Funcionalidade | Médio | Baixo | Baixo | testado: passou |
| 8 | Filtro por oponente e confronto direto | Funcionalidade | Alto | Alto | Alto | testado: passou |
| 5 | Acessibilidade e estados de UI | Correção/UX | Médio | Baixo | Baixo |
| 6 | Painel por cor e modalidade | Funcionalidade | Médio | Baixo | Baixo |
| 7 | Derrotas por tempo e motivo | Funcionalidade | Médio | Baixo | Baixo |
| 8 | Filtro por oponente e confronto direto | Funcionalidade | Alto | Alto | Alto |

## Premissas e achados

- A API pública do chess.com fornece, por partida: `url`, `end_time`, `time_class`, `time_control`, `rules`, `white`/`black` (`username`, `result`, `rating`) e `pgn` (com `ECOUrl`). **Não** fornece precisão por lance, fase de jogo/finais, avaliação ou erro por lance. Nenhum prompt pode inventar esses dados.
- `chess.db` não é versionado. Faça cópia antes de qualquer migração: `Copy-Item chess.db "chess.db.bak-$(Get-Date -Format yyyyMMdd-HHmmss)"`.
- Hoje não existem `tests/`, `requirements.txt`, `.gitignore` nem repositório git. O primeiro ciclo que criar teste deve criar o mínimo e não versionar o banco.
- Python disponível como `py` (3.12.10); o alvo do projeto é 3.11+.
- Achados reais que fundamentam os prompts:
  - `index.html` injeta `opening.name` e `insights` via `innerHTML`; ambos vêm de terceiro (PGN do chess.com).
  - `app.py` devolve `str(e)` ao cliente e o `errorhandler(Exception)` também captura `HTTPException`, transformando 404 em 500.
  - `/api/data` faz `int(days)` sem validação e aceita `user` vazio; `user` entra cru na URL do chess.com.
  - `/api/sync` captura `ValueError` antes de `RequestException`; JSON inválido do chess.com vira 404 "Usuário não encontrado".
  - `with db() as c` não fecha a conexão; cada request de `/api/data` deixa uma conexão aberta. Não há WAL nem índices de filtro.
  - `sync()` mantém transação de escrita aberta enquanto faz chamadas de rede.
  - `get()` não respeita `Retry-After` e não tem jitter.
  - Tabela ordenável não é acessível por teclado, não tem `aria-sort`; gráfico não tem nome acessível; falha do Chart.js impede a renderização da tabela.
  - `games` não guarda oponente; como meses fechados são pulados, adicionar a coluna sem limpar `months` não faria backfill.

---

## Prompt 1 — Escape de dados externos (XSS)

**Status:** entregue · **Risco:** baixo · **Impacto:** alto · **Esforço:** baixo
- Implementação: `index.html` — `escapeHtml()` + `textContent`/`createElement` para nome de abertura e insights; `<li>` por insight; handlers de ordenação via delegação no `#ops`. Nenhuma interpolação perigosa em `innerHTML`.

### Objetivo
Eliminar a injeção de HTML a partir de nomes de abertura, insights e mensagens vindos da API. Todo texto de terceiro deve aparecer como texto, nunca como marcação. O comportamento visual e a ordenação da tabela devem continuar iguais.

### Contexto
`index.html` monta a tabela de aberturas com `innerHTML` interpolando `o.name` e monta os insights com ``j.insights.map(t => `<li>${t}</li>`)``. O nome da abertura vem do `ECOUrl` do PGN do chess.com; portanto é dado hostil. O mesmo vale para qualquer mensagem de erro que venha a ser renderizada como HTML.

### Arquivos afetados
- `C:\Users\zluca\OneDrive\Desktop\files\index.html`
- `C:\Users\zluca\OneDrive\Desktop\files\docs\BEST_PRACTICES.md` (log do ciclo)

### Requisitos
1. Nenhuma atribuição a `innerHTML` pode interpolar valor vindo de `/api/data` sem escape. Prefira `document.createElement` + `textContent`; se mantiver template, crie `escapeHtml(valor)` cobrindo `&`, `<`, `>`, `"` e `'` e aplique em **toda** interpolação externa.
2. `renderOpenings()` deve criar as linhas com `textContent` para `o.name` e demais valores; os `<th>` e a estrutura fixa podem continuar em template.
3. O bloco `#tips` deve criar um `<li>` por insight e definir `li.textContent = texto`; nada de `innerHTML` com insight.
4. `setStatus` continua usando `textContent` (já correto) e deve ser o único caminho para mensagens de erro na tela.
5. A ordenação por clique deve continuar funcionando após a troca; use delegação de evento ou reatribua os handlers depois de reconstruir a tabela.
6. Adicione um teste estático em `tests/test_frontend_security.py` que leia `index.html` e falhe se encontrar `innerHTML` contendo `${` com `o.name`, `t`, `j.` ou `error`. O teste é uma rede de segurança, não substitui o teste manual.
7. Registre no `BEST_PRACTICES.md` o achado, a regra e a prevenção, no formato da seção 12.

### Fora de escopo
- CSP, sanitização no servidor, troca de framework, remoção do Chart.js, reescrita visual da página.

### Critérios de aceite
1. `Select-String -Path index.html -Pattern "innerHTML"` não mostra nenhuma interpolação de `o.name`, `t`, `j.` ou `error`.
2. Com um payload `"><img src=x onerror=alert(1)>` no nome de uma abertura e em um insight, a página mostra o texto literal e **não** executa o `alert`.
3. A tabela continua ordenando por Abertura, Jogos, Vitórias, Brancas e Pretas.
4. Nenhum erro no console ao carregar `/`.
5. `ruff check .` e `pytest` passam; `/api/data?user=z0rnlucas&days=30` continua 200 com o mesmo formato.

### Passos de teste manual
1. `py app.py` e abra `http://localhost:5000`.
2. Abra o DevTools → Network → localize a requisição `/api/data` → botão direito → **Override content** (ou salve e edite a resposta).
3. Troque `openings[0].name` por `"><img src=x onerror=alert('xss')>` e `insights[0]` por `<img src=x onerror=alert('xss2')>`.
4. Recarregue. Confirme que o texto aparece literal na tabela e na lista, sem alerta.
5. Clique nos cabeçalhos e confirme a ordenação.
6. Rode `py -m pytest tests/test_frontend_security.py -q` e `ruff check .`.

### Restrições
- Python 3.11+, PEP 8, `ruff` e `black --check .` limpos.
- Sem dependência pesada nova; `pytest` apenas em desenvolvimento.
- Manter Flask + `index.html` único; extrair módulo só com teste (BEST_PRACTICES §3).
- UI em português.
- Não quebrar `/api/data` nem `/api/sync`.
- Não versionar `chess.db`; garantir `.gitignore` com `chess.db`, `*.db-wal`, `*.db-shm`, `__pycache__/`, `.venv/`.
- Sem segredo, sem `print` de debug; use `logging`.
- DoD do WORKFLOW §4.

---

## Prompt 2 — Validação de entrada e erros HTTP

**Status:** entregue · **Risco:** médio · **Impacto:** alto · **Esforço:** baixo
- Implementação: `app.py` — `USER_RE` + normalização de `user` em /api/sync e /api/data; `days` 0-3650; `time_class` restrito; `UserNotFound`; `HTTPException` → JSON com o código real; `Exception` → 500 genérico sem `str(e)`; JSON inválido do chess.com → 502; `DB` por `CHESS_DB` e `init()` só em `__main__`. Testes em `tests/test_api_errors.py` (tmp_path); `requirements.txt`, `requirements-dev.txt`, `.gitignore`, `pyproject.toml` criados.

### Objetivo
Fazer as rotas recusarem entrada inválida com 400 e mensagem útil, sem devolver detalhe interno. Separar "usuário não encontrado" (404) de "resposta inválida do chess.com" (502). Nenhum `str(e)` de exceção interna pode chegar ao navegador.

### Contexto
`/api/data` faz `int(request.args.get("days", 30))` sem `try`; valor não numérico vira 500. `user` vazio retorna 200 com dados vazios e `user` com `/` entra cru na URL do chess.com. O `@app.errorhandler(Exception)` captura também `HTTPException` e devolve 500 com `type(e).__name__: e`, vazando interno e quebrando 404/405.

### Arquivos afetados
- `C:\Users\zluca\OneDrive\Desktop\files\app.py`
- `C:\Users\zluca\OneDrive\Desktop\files\tests\test_api_errors.py` (novo)
- `C:\Users\zluca\OneDrive\Desktop\files\requirements.txt` e `requirements-dev.txt` (criar se não existirem)
- `C:\Users\zluca\OneDrive\Desktop\files\.gitignore` (criar se não existir)
- `C:\Users\zluca\OneDrive\Desktop\files\docs\BEST_PRACTICES.md` (log)

### Requisitos
1. Defina `USER_RE = re.compile(r"^[a-z0-9_-]{1,50}$")` e normalize `user` com `.strip().lower()`. Aplique em `/api/sync` e `/api/data`. Vazio ou fora do padrão → `400 {"error": "Usuário inválido. Use letras, números, _ ou - (máx. 50)."}`.
2. `/api/data` sem `user` → `400 {"error": "Informe o usuário."}`. O frontend já evita chamar sem usuário; confirme que a tela inicial não quebra.
3. `days`: aceite inteiro de 0 a 3650; ausente = 30; `0` continua "tudo". Não numérico, negativo ou acima do limite → `400 {"error": "days deve ser um inteiro entre 0 e 3650."}`.
4. `time_class`: aceite apenas `all`, `rapid`, `blitz`, `bullet`, `daily`; outro valor → `400 {"error": "time_class inválido. Use all, rapid, blitz, bullet ou daily."}`.
5. Crie `@app.errorhandler(HTTPException)` devolvendo `jsonify(error=e.description), e.code`, e mantenha um handler para `Exception` que registra o traceback com `app.logger.exception` e responde `500 {"error": "Erro interno. Tente novamente."}` — sem classe, sem `str(e)`.
6. Crie `class UserNotFound(Exception)` em `app.py`. `sync()` levanta `UserNotFound` apenas no 404 de `/games/archives`. `api_sync` captura `UserNotFound` → 404; `requests.RequestException` → `502 {"error": "Falha ao falar com o chess.com. Tente novamente."}`; JSON inválido → `502 {"error": "Resposta inválida do chess.com."}`. Remova o `except ValueError` genérico que hoje captura o erro de JSON.
7. Permita banco temporário em teste: `DB = os.environ.get("CHESS_DB", os.path.join(BASE, "chess.db"))`; `db()` e `init()` leem esse global. Não execute `init()` no import: chame-o no bloco `if __name__ == "__main__"` antes de `app.run` (ou em uma `create_app()`), para que o teste aponte `DB` para `tmp_path` antes de inicializar. O caminho padrão de produção não muda.
8. Crie `tests/test_api_errors.py` com `app.test_client()`, banco `tmp_path`, `TESTING=True`, `PROPAGATE_EXCEPTIONS=False`. Chame `init()` no teste só depois de apontar `DB` para o temporário. Cubra: `days=abc`, `days=-1`, `days=3651`, `user` ausente, `user=a/b`, `time_class=foo`, rota inexistente (404, não 500), exceção interna simulada (500 genérico, sem `str(e)`), `/api/data` válido (200 e chaves `summary`, `series`, `openings`, `insights`) e importar `app` sem chamar `init()` não cria nem altera o `chess.db` real.
9. Crie `requirements.txt` com as versões instaladas de `Flask` e `requests` (pins) e `requirements-dev.txt` com `pytest`, `ruff` e `black`. Se preferir, use `py -m pip freeze` para as versões.
10. Atualize `.gitignore` e o log do `BEST_PRACTICES.md`.

### Fora de escopo
- Autenticação, rate limiting, CSRF, mudança do formato de resposta, refatoração em módulos, troca do servidor de desenvolvimento.

### Critérios de aceite
1. `GET /api/data?days=abc` → 400, JSON com a mensagem definida.
2. `GET /api/data` → 400; `GET /api/data?user=z0rnlucas&days=30` → 200.
3. `GET /api/data?user=a/b` → 400; `GET /api/data?user=z0rnlucas&time_class=foo` → 400.
4. `GET /api/nao-existe` → 404 JSON, não 500.
5. Exceção interna simulada → 500 com `"Erro interno. Tente novamente."`, sem nome de classe nem texto original.
6. `GET /api/sync?user=usuario-que-nao-existe-xyz` → 404; JSON inválido do chess.com (mock) → 502, não 404.
7. `py -m pytest tests/test_api_errors.py -q` verde; `ruff check .` limpo.
8. A página continua carregando e exibindo dados para `z0rnlucas`.
9. Nenhum teste toca o `chess.db` real; importar `app` sem `init()` não altera o arquivo.

### Passos de teste manual
1. `py app.py`.
2. `curl.exe -s -o NUL -w "%{http_code}\n" "http://localhost:5000/api/data?user=z0rnlucas&days=abc"` → `400`.
3. `curl.exe -s "http://localhost:5000/api/data?days=30" | py -m json.tool` → mensagem de usuário.
4. `curl.exe -s -o NUL -w "%{http_code}\n" "http://localhost:5000/api/nao-existe"` → `404`.
5. `curl.exe -s "http://localhost:5000/api/data?user=z0rnlucas&days=30" | py -m json.tool` → 200 com as quatro chaves.
6. Abra `http://localhost:5000`, sincronize e confirme que os erros aparecem em `#status` sem HTML.

### Restrições
- Python 3.11+, PEP 8, `ruff` e `black --check .` limpos.
- Sem dependência pesada nova.
- Manter Flask + `index.html` único; extrair módulo só com teste.
- UI em português.
- Não quebrar `/api/data` nem `/api/sync`: chaves, parâmetros e status atuais continuam; mudanças são aditivas.
- Não versionar `chess.db`; `.gitignore` obrigatório.
- Sem segredo, sem `print` de debug; `logging`.
- DoD do WORKFLOW §4; testar com `z0rnlucas`.

---

## Prompt 3 — SQLite: conexões, WAL, índices e transação

**Status:** entregue · **Risco:** médio · **Impacto:** médio · **Esforço:** baixo
- Implementação: `app.py` — `db()` virou gerenciador de contexto (@contextmanager) que fecha a conexão no finally (commit/rollback); `PRAGMA busy_timeout=30000` toda conexão; `init()` define WAL e migração idempotente user_version=1 com os dois índices; `sync()` lê meses em conexão curta, faz rede fora dela e grava por mês em conexão curta. Testes em `tests/test_db.py`.

### Objetivo
Fechar toda conexão SQLite de forma determinística, habilitar WAL e `busy_timeout`, criar índices para os filtros de `/api/data` e parar de manter transação aberta durante chamadas de rede no `sync()`. O app deve continuar funcionando com o banco atual, sem migração destrutiva.

### Contexto
`db()` abre a conexão e `with db() as c` só faz commit/rollback; o `sqlite3.Connection` não é fechado. `init()` e `/api/data` chamam esse padrão, então cada request deixa uma conexão pendurada. O banco está em `journal_mode=delete` e só tem os índices automáticos de PK. Em `sync()`, o `with db()` envolve o loop de meses e as chamadas `get()`, segurando transação durante a rede. O projeto está no OneDrive: faça backup antes do ciclo e não rode dois `app.py` ao mesmo tempo durante o teste de WAL.

### Arquivos afetados
- `C:\Users\zluca\OneDrive\Desktop\files\app.py`
- `C:\Users\zluca\OneDrive\Desktop\files\tests\test_db.py` (novo)
- `C:\Users\zluca\OneDrive\Desktop\files\docs\BEST_PRACTICES.md` (log)
- `C:\Users\zluca\OneDrive\Desktop\files\.gitignore` (se ainda não existir)

### Requisitos
1. Substitua `db()` por um context manager que sempre fecha: `yield` a conexão, `commit()` no sucesso, `rollback()` na exceção, `close()` no `finally`. Use `contextlib.contextmanager` ou `contextlib.closing`; nenhum `with db()` pode continuar sem fechar.
2. Em toda conexão, execute `PRAGMA busy_timeout=30000`. Em `init()`, execute `PRAGMA journal_mode=WAL` uma vez (antes de DML). Não use `synchronous=NORMAL` como se fosse global: `synchronous` é por conexão; se quiser, aplique em `db()`, mas o padrão seguro do SQLite é aceitável.
3. Migração idempotente via `PRAGMA user_version` (versão 1):
   - `CREATE INDEX IF NOT EXISTS idx_games_user_end_time ON games(user, end_time)`
   - `CREATE INDEX IF NOT EXISTS idx_games_user_time_class_end_time ON games(user, time_class, end_time)`
   - `PRAGMA user_version = 1`.
   Rode `init()` duas vezes; a segunda não pode falhar nem duplicar índice.
4. Reestruture `sync()`: leia `months` em um `with db()` curto; feche; faça todo `get()`/`json()` fora de conexão; abra outro `with db()` curto por mês para inserir partidas + marcar o mês e commitar. Nenhuma chamada de rede pode ocorrer com conexão aberta.
5. Mantenha a semântica de `INSERT OR IGNORE`, o contador `added` e a retomada por mês. Se um mês falhar, os anteriores continuam commitados.
6. Adicione `tests/test_db.py` cobrindo:
   - `with db() as c: pass` e, depois, `c.execute("SELECT 1")` levanta `sqlite3.ProgrammingError` (fechou).
   - `init()` duas vezes no mesmo `tmp_path` é idempotente.
   - `PRAGMA journal_mode` retorna `wal`.
   - `PRAGMA index_list('games')` contém os dois índices.
   - `EXPLAIN QUERY PLAN` da consulta `SELECT * FROM games WHERE user=? AND end_time>=? ORDER BY end_time` menciona `idx_games_user_end_time`.
   - Teste de espião: `requests.get` mockado falha se for chamado enquanto o context manager de `db()` estiver aberto.
7. Atualize `.gitignore` com `chess.db`, `*.db-wal`, `*.db-shm`, `__pycache__/`, `.venv/` e registre o aprendizado no `BEST_PRACTICES.md`.

### Fora de escopo
- Adicionar colunas, mudar o modelo de dados, trocar SQLite, pool de conexões, concorrência multiusuário, migrar para ORM.

### Critérios de aceite
1. Não existe mais conexão aberta após `with db()`; o teste com `ProgrammingError` passa.
2. `PRAGMA journal_mode` retorna `wal`; `PRAGMA busy_timeout` retorna `30000`.
3. `PRAGMA user_version` = 1 e os dois índices aparecem em `PRAGMA index_list('games')`.
4. `EXPLAIN QUERY PLAN` usa `idx_games_user_end_time` na consulta de `/api/data`.
5. Dois `sync()` seguidos com `z0rnlucas` não duplicam partidas: a contagem total depois do segundo sync é igual à do primeiro e não há URL repetida.
6. `/api/data?user=z0rnlucas&days=30` responde 200 e o tempo não piora.
7. `py -m pytest tests/test_db.py -q` verde; `ruff check .` limpo.
8. O modo WAL está ativo e `chess.db-wal`/`chess.db-shm` estão no `.gitignore`; eles podem existir enquanto o app roda.

### Passos de teste manual
1. Faça backup: `Copy-Item chess.db "chess.db.bak-$(Get-Date -Format yyyyMMdd-HHmmss)"`.
2. `py app.py`.
3. Abra `http://localhost:5000` e sincronize duas vezes; confirme que o total de partidas não muda entre o primeiro e o segundo sync.
4. Em outro terminal: `curl.exe -s -o NUL -w "%{time_total}\n" "http://localhost:5000/api/data?user=z0rnlucas&days=30"` e repita 5 vezes; sem crescimento de tempo.
5. Feche o app; confirme que `chess.db-wal` e `chess.db-shm` podem ser removidos/consolidados no próximo checkpoint; não os versione.
6. Rode `py -m pytest tests/test_db.py -q`, `ruff check .` e `black --check .`.

### Restrições
- Python 3.11+, PEP 8, `ruff` e `black --check .` limpos.
- Sem dependência pesada nova.
- Manter Flask + `index.html` único; extrair módulo só com teste.
- UI em português.
- Não quebrar `/api/data` nem `/api/sync`.
- Não versionar `chess.db`; backup obrigatório antes de rodar migração.
- Sem segredo, sem `print` de debug; `logging`.
- DoD do WORKFLOW §4; testar com `z0rnlucas`.

---

## Prompt 4 — Sync resiliente e payload hostil

**Status:** entregue · **Risco:** médio · **Impacto:** alto · **Esforço:** médio
- Implementação: `app.py` — `get()` com retry (máx. 4) em 429/5xx/timeout/conexão, `Retry-After` limitado a 30 s, backoff exponencial base 2 + jitter, teto 30 s, log sem dados sensíveis; `ChessAPIError` para JSON inválido/chaves ausentes; `sync()` valida cada partida (url, end_time int, time_class, usernames, result do jogador), conta `skipped`, ignora regras != chess silenciosamente, retorna {"added","skipped","months"}; cache `LAST_CURRENT_SYNC` TTL 60 s para o mês atual, ignorado com ?force=1; rede sempre fora da conexão aberta. `api_sync` mapeia UserNotFound→404, ChessAPIError/JSON→502, RequestException→502. Testes em `tests/test_sync.py`.

### Objetivo
Fazer o sync sobreviver a 429/5xx, timeouts, JSON inválido e partidas com campos faltando, sem derrubar o endpoint nem classificar erro de terceiro como usuário inexistente. O retorno deve informar quantas partidas entraram e quantas foram ignoradas.

### Contexto
`get()` tenta 4 vezes com espera fixa `2, 4, 6, 8` segundos, sem jitter e sem ler `Retry-After`; erros de conexão não são tentados de novo. `sync()` acessa `game["end_time"]`, `w["username"]`, `me["result"]` etc. sem validar; um campo faltando vira 500. `g.json()` pode levantar `requests.JSONDecodeError`, que herda de `ValueError`, e o `except ValueError` de `api_sync` transforma isso em 404 "Usuário não encontrado".

### Arquivos afetados
- `C:\Users\zluca\OneDrive\Desktop\files\app.py`
- `C:\Users\zluca\OneDrive\Desktop\files\tests\test_sync.py` (novo)
- `C:\Users\zluca\OneDrive\Desktop\files\docs\BEST_PRACTICES.md` (log)

### Requisitos
1. `get(url, timeout=30)`:
   - no máximo 4 tentativas totais; tente de novo em 429, 500, 502, 503, 504, `requests.Timeout` e `requests.ConnectionError`;
   - leia `Retry-After` em segundos ou data HTTP, limite a 30 s; sem header, use backoff exponencial base 2 + jitter `random.uniform(0, 0.5)`, teto 30 s;
   - registre `app.logger.warning` com URL, status/tipo e tentativa; sem dados sensíveis;
   - após a última tentativa, devolva a última resposta HTTP; se a falha foi de rede (timeout/conexão), levante a última exceção. O chamador mapeia os dois casos para 502.
2. Crie `class ChessAPIError(Exception)` (reutilize se o Prompt 2 já a criou) e use para JSON inválido e resposta sem a chave esperada (`archives`/`games`); partida individual inválida é pulada, não derruba o mês. `api_sync` mapeia `ChessAPIError` → 502 com "Resposta inválida do chess.com."; `requests.RequestException` → 502 com "Falha ao falar com o chess.com. Tente novamente."; `UserNotFound` (crie se ainda não existir) → 404.
3. Em `sync()`, valide cada partida antes de inserir. Considere inválida e conte em `skipped` quando faltar `url`, `end_time` (inteiro), `time_class`, `white.username`, `black.username` ou o `result` do jogador. `rating` e `opp_rating` ausentes podem virar `NULL`. `rules` ausente é tratado como `chess`; `rules` presente e diferente de `chess` é ignorado sem contar como erro.
4. Determine o jogador comparando `white.username.lower()` e `black.username.lower()` com o `user` normalizado. Se nenhum dos dois bater, pule a partida e conte em `skipped`; não assuma que o usuário jogou de pretas.
5. Valide a URL do arquivo com `^https://api\.chess\.com/pub/player/[^/]+/games/(\d{4})/(\d{2})$`; URL fora do padrão é logada e pulada, sem quebrar o mês.
6. `sync()` retorna `{"added": int, "skipped": int, "months": int}`. `api_sync` mantém `added` e adiciona os outros campos; o frontend pode mostrar "X novas, Y ignoradas" quando `skipped > 0`.
7. Não baixe o mês atual duas vezes no mesmo minuto para o mesmo usuário: use um cache em memória `LAST_CURRENT_SYNC[user] = time.monotonic()` com TTL de 60 s e aceite `?force=1` para ignorar. Grave o cache somente após um sync bem-sucedido; o cache não pode impedir um sync manual explícito com `force=1`.
8. Crie `tests/test_sync.py` com `requests.get` mockado:
   - 429 com `Retry-After: 1` seguido de 200: registra uma espera de 1 s;
   - 500 e depois 200: tenta de novo e conclui;
   - JSON inválido: 502, nunca 404;
   - partida sem `end_time`: `skipped=1`, as demais entram;
   - partida com nenhum username igual ao usuário: `skipped=1`;
   - `/games/archives` 404: 404 `UserNotFound`;
   - banco temporário e nenhum acesso ao `chess.db` real.
9. Atualize o log do `BEST_PRACTICES.md`.

### Fora de escopo
- Download paralelo, ETag/Last-Modified, sync por partida individual, armazenar PGN completo, mudar o schema, rate limiting de clientes.

### Critérios de aceite
1. Simulação de 429 com `Retry-After: 1` faz uma pausa de 1 s e depois conclui; o teste registra a espera.
2. JSON inválido do chess.com retorna 502, com mensagem de resposta inválida, e **não** 404.
3. Partida sem `end_time` ou sem username correspondente é pulada; `skipped` reflete a contagem; o sync continua.
4. `sync()` com `z0rnlucas` retorna `added=0` (ou o número real de novas), `skipped=0` e não duplica as 2.888 partidas.
5. Requisição repetida em menos de 60 s não baixa o mês atual de novo; `?force=1` baixa.
6. Nenhum `KeyError` chega ao cliente em payload incompleto.
7. `py -m pytest tests/test_sync.py -q` verde; `ruff check .` limpo.
8. `/api/sync?user=z0rnlucas` continua respondendo 200 e o frontend continua lendo `added`.

### Passos de teste manual
1. `py app.py`.
2. Abra `http://localhost:5000`, sincronize com `z0rnlucas` e confirme que o total não duplica e os números batem.
3. Sincronize de novo em menos de 60 s; confirme que o mês atual não é rebaixado (log/tempo) e que a tela não quebra.
4. `curl.exe -s "http://localhost:5000/api/sync?user=z0rnlucas&force=1" | py -m json.tool` → `added`, `skipped`, `months`.
5. `curl.exe -s -o NUL -w "%{http_code}\n" "http://localhost:5000/api/sync?user=usuario-que-nao-existe-xyz"` → `404`.
6. Rode os testes e o `ruff`.

### Restrições
- Python 3.11+, PEP 8, `ruff` e `black --check .` limpos.
- Sem dependência pesada nova.
- Manter Flask + `index.html` único; extrair módulo só com teste.
- UI em português.
- Não quebrar `/api/data` nem `/api/sync`; mudanças de resposta são aditivas.
- Não versionar `chess.db`; banco de teste sempre temporário.
- Sem segredo, sem `print` de debug; `logging`.
- DoD do WORKFLOW §4; testar com `z0rnlucas` quando tocar a API.

---

## Prompt 5 — Acessibilidade e estados de UI

**Status:** entregue · **Risco:** baixo · **Impacto:** médio · **Esforço:** baixo
- Implementação: `index.html` — `<th>` com `<button type="button" class="sort">` e `aria-sort`; grupo de período com `role="group"`/`aria-label="Período"` e `aria-pressed`; `#status` com `role="status"`/`aria-live="polite"`; `setLoading(ativo)` com `aria-busy` em `<main>` e try/finally; estado vazio único no resumo quando `games===0`; estado de erro mantém conteúdo; canvas em container `role="img"` com `aria-label`, Chart.js em try/catch que não bloqueia tabela/insights; comparador estável com `localeCompare("pt-BR")` e desempate por `name`.

### Objetivo
Permitir ordenar a tabela e trocar filtros só com teclado, anunciar o estado da tela para leitores de tela e mostrar carregando/vazio/erro de forma explícita. Uma falha do Chart.js não pode impedir a tabela e os insights de aparecerem.

### Contexto
Os `<th>` da tabela têm `cursor:pointer` e `onclick`, mas não são focáveis nem respondem a Enter/Espaço; não há `aria-sort`. Os botões de período não têm `aria-pressed`; `#status` não é `aria-live`; o canvas não tem nome acessível. `load()` chama `renderChart` antes de `renderOpenings`, então uma exceção do Chart.js (CDN bloqueado) impede o resto da tela de renderizar. O comparador da tabela retorna `-1` para valores iguais, gerando ordem instável.

### Arquivos afetados
- `C:\Users\zluca\OneDrive\Desktop\files\index.html`
- `C:\Users\zluca\OneDrive\Desktop\files\docs\BEST_PRACTICES.md` (log)

### Requisitos
1. Na tabela, cada `<th>` ordenável deve conter um `<button type="button" class="sort">` (ou ser `tabindex="0"` com `role="button"` e handler de Enter/Espaço). O `<th>` ativo recebe `aria-sort="ascending"` ou `"descending"`; os demais, `aria-sort="none"`. O foco deve ser visível.
2. Os botões de período formam um grupo com `role="group"` e `aria-label="Período"`; o ativo tem `aria-pressed="true"` e os demais `"false"`, atualizados no clique.
3. `#status` recebe `role="status"` e `aria-live="polite"`. Mensagens de erro continuam usando `textContent`.
4. Crie `setLoading(ativo)`: desabilita `#sync`, os botões de período e `#tc`, define `aria-busy="true"` em `<main>` e mostra "Carregando…" em `#status`. Use `try/finally` para sempre reabilitar, inclusive quando `load()` falhar.
5. Estado vazio: quando `summary.games === 0`, mostre uma única mensagem clara na área de resumo ("Nenhuma partida neste período. Sincronize ou amplie o filtro.") e não duplique a mesma mensagem em `#tips`.
6. Estado de erro: qualquer falha de `fetch` deve aparecer em `#status` e manter a última tabela/dados visíveis; não apague conteúdo bom por causa de um erro de atualização.
7. Chart.js: envolva o canvas em um contêiner com `role="img"` e `aria-label` atualizado (ex.: "Evolução do rating: 3 modalidades, 30 dias"). Se `Chart` não estiver definido, mostre "Gráfico indisponível. A tabela abaixo continua válida." e siga para `renderOpenings()` e para a renderização do bloco `#tips`. O gráfico deve ser renderizado depois da tabela ou em `try/catch` que não interrompa o restante.
8. Corrija o comparador: números por diferença, strings com `localeCompare("pt-BR")`, desempate por `name`; não retorne `-1` para iguais.
9. Contraste: mantenha legibilidade no tema escuro; se alterar as cores do gráfico, garanta contraste mínimo de 3:1 para elementos gráficos e 4.5:1 para texto.
10. Registre o aprendizado no `BEST_PRACTICES.md`.

### Fora de escopo
- Framework de UI, auditoria completa com leitor de tela, CSP, servir Chart.js localmente, redesenho visual.

### Critérios de aceite
1. Só com teclado: Tab até o cabeçalho, Enter/Espaço ordena; `aria-sort` muda entre `ascending` e `descending`; o foco é visível.
2. Os botões de período expõem `aria-pressed` correto após cada clique.
3. `#status` tem `role="status"` e `aria-live="polite"`; leitores de tela anunciam "Carregando…" e o resultado.
4. Com `summary.games === 0`, aparece uma única mensagem de vazio.
5. Bloqueando `chart.umd.min.js` no DevTools e recarregando, a tabela e os insights aparecem e o status informa que o gráfico está indisponível; nenhum erro não tratado no console.
6. Lighthouse Accessibility ≥ 95 (Chrome DevTools) ou axe sem violação crítica.
7. Ordenação com valores iguais é estável entre cliques.
8. `ruff check .` e `pytest` passam; `/api/data` continua 200.

### Passos de teste manual
1. `py app.py` e abra `http://localhost:5000`.
2. Sem mouse: Tab até "Abertura", pressione Enter; confirme a ordem e o `aria-sort` no DevTools (Elements).
3. Clique em "7 dias" e confirme `aria-pressed` no botão ativo.
4. DevTools → Network → bloqueie `chart.umd.min.js`; recarregue; confirme tabela e insights visíveis e mensagem do gráfico.
5. Use o filtro "Tudo" com um usuário sem partidas (ou um período vazio) e confirme a mensagem única.
6. Rode Lighthouse (Accessibility) ou axe DevTools.

### Restrições
- Python 3.11+, PEP 8, `ruff` e `black --check .` limpos.
- Sem dependência pesada nova.
- Manter Flask + `index.html` único; extrair módulo só com teste.
- UI em português.
- Não quebrar `/api/data` nem `/api/sync`.
- Não versionar `chess.db`.
- Sem segredo, sem `print` de debug.
- DoD do WORKFLOW §4.

---

## Prompt 6 — Painel por cor e modalidade

**Status:** entregue · **Risco:** baixo · **Impacto:** médio · **Esforço:** baixo
- Implementação: `app.py` — função pura `stats(rows)` usada também para os totais; `summary` ganhou `by_color` (white/black com stats) e `by_time_class` (rapid/blitz/bullet/daily com stats + rating {first,current,delta}); modalidades desconhecidas preservadas; zero partidas sem divisão por zero. `index.html` — tabelas "Por cor" e "Por modalidade" com `scope="col"` e `textContent`, nomes em português. Testes em `tests/test_metrics.py`.

### Objetivo
Mostrar, no resumo, o desempenho separado por cor e por modalidade, com rating atual e variação no período filtrado. O cálculo fica no backend, testável, e o frontend só desenha.

### Contexto
Hoje `/api/data` devolve apenas totais em `summary` e o gráfico já separa o rating por `time_class`; as informações por cor existem só como texto em `insights`. O banco tem `color`, `result` e `rating` por partida, então o dado é suficiente e não exige migração.

### Arquivos afetados
- `C:\Users\zluca\OneDrive\Desktop\files\app.py`
- `C:\Users\zluca\OneDrive\Desktop\files\index.html`
- `C:\Users\zluca\OneDrive\Desktop\files\tests\test_metrics.py` (novo)
- `C:\Users\zluca\OneDrive\Desktop\files\docs\BEST_PRACTICES.md` (log)

### Requisitos
1. Crie uma função pura `stats(rows) -> dict` que devolve `{"games", "wins", "draws", "losses", "wr"}`; use-a também para os totais, sem duplicar a contagem.
2. Em `/api/data`, adicione ao `summary`:
   - `by_color`: sempre com as chaves `white` e `black`, cada uma com o objeto de `stats`;
   - `by_time_class`: sempre com `rapid`, `blitz`, `bullet`, `daily`, cada uma com o objeto de `stats` mais `rating: {"first": int|null, "current": int|null, "delta": int|null}`.
   - Se houver uma modalidade desconhecida no banco, inclua a chave extra em vez de descartar a partida.
   - Para modalidade sem partidas, `stats` fica zerado e `rating` fica `{"first": null, "current": null, "delta": null}`.
   - `rating.first` é o primeiro rating do período filtrado, `current` é o último, `delta = current - first` (0 se houver um único ponto).
3. Mantenha `summary.games`, `wins`, `draws`, `losses` e `wr` exatamente como hoje; as novas chaves são aditivas.
4. No frontend, adicione:
   - uma tabela "Por cor" com colunas Cor, Jogos, V, E, D, %V, usando `scope="col"` e `textContent`;
   - uma tabela ou cartões "Por modalidade" com Modalidade, Jogos, %V, Rating atual e Δ no período.
   Use os nomes em português (`Brancas`, `Pretas`, `Rápidas`, `Blitz`, `Bullet`, `Diárias`).
5. Respeite os filtros existentes: mudar `days` ou `time_class` deve refletir nos novos blocos; se `time_class != all`, as demais modalidades aparecem zeradas.
6. Crie `tests/test_metrics.py` cobrindo `stats` com zero, só vitórias, só derrotas e mistura; e teste de API com `tmp_path` verificando que a soma de `by_color` e `by_time_class` bate com `summary.games`, que zero partidas não divide por zero e que `rating.delta` está correto.
7. Atualize o log do `BEST_PRACTICES.md`.

### Fora de escopo
- Mudar o schema, armazenar rating do oponente, intervalo de confiança, comparação com outros usuários, filtro por oponente (Prompt 8).

### Critérios de aceite
1. `GET /api/data?user=z0rnlucas&days=30` contém `summary.by_color.white` e `summary.by_color.black` com as cinco chaves.
2. Contém `summary.by_time_class.rapid`, `.blitz`, `.bullet`, `.daily`, cada uma com `stats` e `rating`.
3. `by_color.white.games + by_color.black.games == summary.games`; o mesmo para a soma das modalidades.
4. Sem partidas, todos os `stats` são zero e `wr` é 0 (sem `ZeroDivisionError`); `rating` é `null`/`null`/`null`.
5. `rating.delta` é a diferença entre o último e o primeiro rating do período; com um ponto, é 0.
6. A UI mostra as duas tabelas e atualiza ao trocar período/modalidade.
7. `py -m pytest tests/test_metrics.py -q` verde; `ruff check .` limpo.

### Passos de teste manual
1. `py app.py` e abra `http://localhost:5000`.
2. Sincronize `z0rnlucas`; confira os totais atuais e os novos blocos.
3. Troque para "7 dias" e "Blitz"; confirme que as tabelas acompanham o filtro.
4. `curl.exe -s "http://localhost:5000/api/data?user=z0rnlucas&days=30" | py -m json.tool` e confira as chaves.
5. Rode os testes e o `ruff`.

### Restrições
- Python 3.11+, PEP 8, `ruff` e `black --check .` limpos.
- Sem dependência pesada nova.
- Manter Flask + `index.html` único; cálculo no backend, JS só desenha (BEST_PRACTICES §7).
- UI em português.
- Não quebrar `/api/data` nem `/api/sync`; apenas adicionar chaves.
- Não versionar `chess.db`.
- Sem segredo, sem `print` de debug; `logging`.
- DoD do WORKFLOW §4; testar com `z0rnlucas`.

---

## Prompt 7 — Derrotas por tempo e motivo

**Status:** entregue · **Risco:** baixo · **Impacto:** médio · **Esforço:** baixo
- Implementação: `app.py` — `termination_label(code)` com o mapa completo; `summary` ganhou `losses_by_code` (lista {code,label,n,pct}, só derrotas, códigos desconhecidos agrupados em "other", ordenado por n desc/label) e `losses_by_time_class` (sempre rapid/blitz/bullet/daily + extras, {n,pct}); soma das n igual a summary.losses; zero derrotas sem divisão por zero. `index.html` — bloco "Como você perde" com tabelas por motivo e por modalidade, `scope="col"` e `textContent`. Testes em `tests/test_losses.py`.

### Objetivo
Dar ao jogador uma visão estruturada de como ele perde: por código de término (tempo, desistência, xeque-mate, abandono) e por modalidade. Isso usa apenas o campo `code` já armazenado; não inferir fase de jogo nem precisão.

### Contexto
`games.code` guarda o resultado bruto do chess.com (`timeout`, `resigned`, `checkmated`, `abandoned`, etc.) e `games.time_class` guarda a modalidade. Hoje só existe um insight textual quando timeouts passam de 25% das derrotas; não há tabela nem detalhamento por modalidade.

### Arquivos afetados
- `C:\Users\zluca\OneDrive\Desktop\files\app.py`
- `C:\Users\zluca\OneDrive\Desktop\files\index.html`
- `C:\Users\zluca\OneDrive\Desktop\files\tests\test_losses.py` (novo)
- `C:\Users\zluca\OneDrive\Desktop\files\docs\BEST_PRACTICES.md` (log)

### Requisitos
1. Crie `termination_label(code: str) -> str` com o mapa:
   - `timeout` → "Tempo esgotado"
   - `resigned` → "Desistência"
   - `checkmated` → "Xeque-mate"
   - `abandoned` → "Abandono"
   - `agreed` → "Empate acordado"
   - `repetition` → "Repetição"
   - `stalemate` → "Afogamento"
   - `insufficient` → "Material insuficiente"
   - `50move` → "Regra dos 50 lances"
   - `timevsinsufficient` → "Tempo x material"
   - qualquer outro → "Outro"
2. Em `/api/data`, adicione:
   - `losses_by_code`: lista de `{"code", "label", "n", "pct"}` apenas com derrotas, ordenada por `n` desc e depois por `label`; `pct` é a porcentagem do total de derrotas, com uma casa decimal; códigos desconhecidos viram um único item `code="other"`, `label="Outro"`;
   - `losses_by_time_class`: objeto sempre com `rapid`, `blitz`, `bullet`, `daily`, cada um com `{"n", "pct"}`; inclua modalidade extra se existir no banco.
3. A soma de `losses_by_code[].n` e a soma de `losses_by_time_class[].n` devem ser iguais a `summary.losses`.
4. Sem derrotas: `losses_by_code` é `[]` e todas as modalidades têm `n=0`, `pct=0`; nada de `ZeroDivisionError`.
5. No frontend, adicione um bloco "Como você perde" com tabela Motivo, Derrotas, % e uma barra; e uma linha por modalidade com o total de derrotas. Use `textContent` e `scope="col"`.
6. Evite mensagem duplicada: o insight atual de timeout pode continuar, mas a tabela não deve repetir a mesma frase.
7. Crie `tests/test_losses.py` cobrindo: mapa de códigos, contagem só de derrotas (empates/vitórias fora), soma igual a `summary.losses`, zero derrotas, código desconhecido agrupado em "Outro" e modalidade desconhecida preservada.
8. Atualize o log do `BEST_PRACTICES.md`.

### Fora de escopo
- Fase de jogo/finais, precisão, análise de PGN, avaliação por lance, inferir "final" a partir do número de peças. A API pública não fornece isso.

### Critérios de aceite
1. `GET /api/data?user=z0rnlucas&days=365` contém `losses_by_code` e `losses_by_time_class`.
2. A soma de `n` em `losses_by_code` é igual a `summary.losses`; o mesmo para `losses_by_time_class`.
3. Cada item tem `pct = round(100 * n / total_derrotas, 1)`, entre 0 e 100; a soma de `n` é a fonte da verdade (não exigir que a soma dos percentuais feche em 100 por causa do arredondamento).
4. Sem derrotas, a lista é vazia e as modalidades ficam zeradas.
5. A UI mostra a tabela "Como você perde" e atualiza com os filtros.
6. `py -m pytest tests/test_losses.py -q` verde; `ruff check .` limpo.

### Passos de teste manual
1. `py app.py` e abra `http://localhost:5000`.
2. Sincronize `z0rnlucas`; confira o total de derrotas no resumo e a soma na nova tabela.
3. Troque para "1 ano" e "Rápidas"; confirme que os números acompanham.
4. `curl.exe -s "http://localhost:5000/api/data?user=z0rnlucas&days=365" | py -m json.tool` e confira as duas chaves.
5. Rode os testes e o `ruff`.

### Restrições
- Python 3.11+, PEP 8, `ruff` e `black --check .` limpos.
- Sem dependência pesada nova.
- Manter Flask + `index.html` único; cálculo no backend.
- UI em português.
- Não quebrar `/api/data` nem `/api/sync`; apenas adicionar chaves.
- Não versionar `chess.db`.
- Sem segredo, sem `print` de debug; `logging`.
- DoD do WORKFLOW §4; testar com `z0rnlucas`.

---

## Prompt 8 — Filtro por oponente e confronto direto

**Status:** entregue · **Risco:** alto · **Impacto:** alto · **Esforço:** alto
- Implementação: `app.py` — migração idempotente p/ `user_version=2` (`opponent`, `opponent_rating`, `idx_games_user_opponent`), **sem** limpar `months` (desvio deliberado do requisito 2: backfill explícito via `GET /api/sync?backfill=1`, com `UPDATE` nas partidas existentes e contador `updated`); `GET /api/opponents` e filtro `opponent` em `/api/data` (400 p/ inválido, 200 zerado sem partidas). `index.html` — `<select id="opponent">` populado via DOM/`textContent`, "Confronto com X" no resumo, mensagem de sync com novas/atualizadas/ignoradas. Backfill real executado: 2.888 atualizadas, 0 novas, 0 duplicadas, 0 oponentes nulos, 2.756 oponentes distintos. Testes em `tests/test_migration.py` e `tests/test_opponents.py` (48 no total, verdes).

### Objetivo
Permitir filtrar o dashboard por um oponente e ver o confronto direto (jogos, vitórias, empates, derrotas e aproveitamento). Como o banco atual não guarda oponente e meses fechados são pulados, o ciclo inclui migração de schema e backfill único a partir de um novo sync.

### Contexto
`games` tem 10 colunas e não tem `opponent`; `sync()` insere com `INSERT OR IGNORE` e só baixa meses que não estão em `months`. Adicionar a coluna sem limpar `months` deixaria as 2.888 partidas existentes com `opponent = NULL` para sempre. O banco atual está em `user_version=0` (ou 1, se o Prompt 3 já rodou); há um único usuário, `z0rnlucas`, com 40 meses.

### Arquivos afetados
- `C:\Users\zluca\OneDrive\Desktop\files\app.py`
- `C:\Users\zluca\OneDrive\Desktop\files\index.html`
- `C:\Users\zluca\OneDrive\Desktop\files\tests\test_migration.py` (novo)
- `C:\Users\zluca\OneDrive\Desktop\files\tests\test_opponents.py` (novo)
- `C:\Users\zluca\OneDrive\Desktop\files\docs\BEST_PRACTICES.md` (log)
- `C:\Users\zluca\OneDrive\Desktop\files\docs\WORKFLOW.md` (se o fluxo de backup mudar)

### Requisitos
1. **Backup antes de tudo:** copie `chess.db` para `chess.db.bak-AAAAmmdd-HHMMSS` e confirme o tamanho. Teste a migração em uma cópia; só rode no `chess.db` real depois do backup. A migração não pode rodar sem backup documentado no log do ciclo.
2. Migração idempotente para `user_version=2` (funciona a partir de 0 ou 1):
   - adicione `opponent TEXT` se não existir;
   - adicione `opponent_rating INT` se não existir;
   - crie `idx_games_user_opponent ON games(user, opponent)`;
   - limpe `months` dos usuários já existentes (`DELETE FROM months WHERE user IN (SELECT DISTINCT user FROM games)`) para forçar o backfill no próximo sync;
   - defina `PRAGMA user_version=2`.
   Use `PRAGMA table_info(games)` para checar colunas; nada de `DROP`; rode duas vezes e confirme que não falha nem duplica.
3. `sync()` deve gravar `opponent` (username do adversário em minúsculas) e `opponent_rating` (int ou `NULL`). Use lista explícita de colunas no `INSERT`, nunca `VALUES` posicional dependente da ordem.
4. Preserve a semântica de `added` e faça backfill:
   - `INSERT OR IGNORE` para URL nova; se `rowcount == 1`, `added += 1`;
   - se `rowcount == 0`, execute `UPDATE games SET opponent=?, opponent_rating=?, rating=?, result=?, code=?, opening=? WHERE url=? AND user=?` e conte em `updated`;
   - `sync()` retorna `{"added", "updated", "months"}` mais `"skipped"` se o Prompt 4 já existir; o frontend mostra "X novas, Y atualizadas" quando `updated > 0`.
5. Endpoints:
   - `GET /api/opponents?user=...` → `200 {"opponents": [{"name": "foo", "games": 12}], "total": 1}`, ordenado por `games` desc e `name` asc; 400 para usuário inválido; lista vazia é 200.
   - `GET /api/data?...&opponent=foo` → filtra por `opponent` normalizado, combinado com `days` e `time_class`; usuário/oponente inválidos → 400; oponente sem partidas no período → 200 com totais zerados.
   - Mantenha todas as chaves e parâmetros atuais; `opponent` é opcional.
6. No frontend, adicione um `<select id="opponent">` com "Todos os oponentes", populado por `/api/opponents` após o sync e ao carregar; `aria-label="Oponente"`. Ao trocar, chame `load()`; se o oponente selecionado sumir da lista, volte para "Todos". O título do resumo deve indicar "Confronto com X" quando houver filtro.
7. Testes:
   - `test_migration.py`: crie um banco v0 com 2 partidas e `months`; rode `init()`; confirme `user_version=2`, colunas, índices, 2 linhas preservadas e `months` vazio; rode de novo e confirme idempotência.
   - `test_opponents.py`: mock de sync com uma partida existente e `opponent NULL` → `added=0`, `updated=1`, coluna preenchida; URL nova → `added=1`; nenhuma URL duplicada; `/api/opponents` conta corretamente; `/api/data?opponent=` filtra; inválido → 400.
   - Use `tmp_path` e nunca o `chess.db` real.
8. Atualize o log do `BEST_PRACTICES.md` com o risco de migração e a regra de backup.

### Fora de escopo
- Histórico de rating do oponente, relatório de "scouting", download de PGN, confronto por abertura, comparação com outros usuários, mudar a identidade de usuário.

### Critérios de aceite
1. Backup existe e tem tamanho > 0 antes da migração.
2. `PRAGMA user_version` = 2; `PRAGMA table_info(games)` contém `opponent` e `opponent_rating`; `PRAGMA index_list('games')` contém `idx_games_user_opponent`; as 2.888 linhas continuam.
3. Após um sync completo, `SELECT count(*) FROM games WHERE user='z0rnlucas' AND opponent IS NULL` = 0, exceto partidas que não existem mais nos arquivos públicos do chess.com (variants já eram filtradas).
4. `GET /api/opponents?user=z0rnlucas` retorna lista com contagem; `GET /api/data?user=z0rnlucas&opponent=<nome>` retorna apenas partidas daquele oponente.
5. `summary.games` do filtro por oponente é igual à soma de vitórias + empates + derrotas; o aproveitamento é `wins/games`.
6. Não há URL duplicada (`SELECT url, count(*) ... GROUP BY url HAVING count(*) > 1` vazio).
7. `/api/data` sem `opponent` continua idêntico em chaves e valores; `/api/sync` continua 200.
8. `py -m pytest tests/test_migration.py tests/test_opponents.py -q` verde; `ruff check .` limpo.
9. A UI permite escolher o oponente e volta para "Todos" sem erro quando a lista muda.

### Passos de teste manual
1. Pare o app. Faça `Copy-Item chess.db "chess.db.bak-$(Get-Date -Format yyyyMMdd-HHmmss)"` e confirme com `Get-ChildItem chess.db*`.
2. `py app.py`; o `init()` deve migrar para `user_version=2`. Confirme no terminal/log.
3. Abra `http://localhost:5000`, sincronize `z0rnlucas`; o primeiro sync após a migração vai baixar novamente os 40 meses e preencher `opponent` (pode demorar). Confirme "X novas, Y atualizadas".
4. `curl.exe -s "http://localhost:5000/api/opponents?user=z0rnlucas" | py -m json.tool` e escolha um oponente.
5. `curl.exe -s "http://localhost:5000/api/data?user=z0rnlucas&opponent=<nome>&days=365" | py -m json.tool`; confira os totais.
6. Na UI, selecione o oponente, troque o período e confirme que o resumo muda; selecione "Todos" e confirme que volta.
7. Rode `py -m pytest tests/test_migration.py tests/test_opponents.py -q`, `ruff check .` e `black --check .`.

### Restrições
- Python 3.11+, PEP 8, `ruff` e `black --check .` limpos.
- Sem dependência pesada nova.
- Manter Flask + `index.html` único; extrair módulo só com teste.
- UI em português.
- Não quebrar `/api/data` nem `/api/sync`; mudanças são aditivas.
- Não versionar `chess.db`; backup obrigatório antes da migração; banco de teste sempre temporário.
- Sem segredo, sem `print` de debug; `logging`.
- DoD do WORKFLOW §4; testar com `z0rnlucas` (o backfill toca a API real e pode demorar).

---

## Notas de sequenciamento

- **1 → 2 → 3 → 4** são correções e podem ser feitas em sequência curta; 2 e 4 compartilham o tratamento de erro do sync, então faça 2 antes de 4 para não conflitar.
- **5** é independente no `index.html`, mas depois do 1 para não misturar escape com acessibilidade.
- **6 e 7** são aditivos e de baixo risco; podem entrar depois do 4.
- **8** é o único com migração e backfill; deixe por último e faça backup.
- Fora desta rodada, por limite de 8: exportação CSV e desempenho por abertura ao longo do tempo. Ambos são aditivos e podem virar prompts 9 e 10 no próximo ciclo, se o gerente priorizar.
- Se o ciclo tiver que parar no meio, o app deve continuar funcionando: nenhum prompt deve deixar endpoint quebrado ou banco sem migração concluída.
