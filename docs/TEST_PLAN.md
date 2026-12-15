# plano de teste — ciclo 1 (prompts 1‑4)

> **Regra:** não subir servidor, não rodar sync, não mexer em `app.py`, `index.html`, `PROMPTS.md` nem `BEST_PRACTICES.md`. Não mexer em `chess.db`. Este documento apenas registra os casos de teste e o que precisa de validação manual/do usuário.

---

## prompt 1 — escape de dados externos (XSS)

### critérios de aceite → casos de teste numerados

| # | caso de teste | comando / ação | resultado esperado | evidência |
|---|---|---|---|---|
| 1 | `innerHTML` não contém interpolação de `o.name`, `t`, `j.` ou `error` | `Select-String -Path index.html -Pattern "innerHTML"` — verificar que não há template string com essas variáveis | `Select-String` não retorna linha nenhuma (ou apenas os `<th>`/estrutura fixa, não a interpolação) | saída do comando no terminal |
| 2 | payload `"><img src=x onerror=alert(1)>` no nome de abertura não executa alert | 1. `py app.py` 2. abrir `http://localhost:5000` 3. no DevTools → Network → `/api/data` → **Override content** 4. substituir `openings[0].name` por `"><img src=x onerror=alert(1)>"` 5. recarregar | o texto `"><img src=x onerror=alert(1)>"` aparece literal na tabela e nenhum `alert` é exibido | screenshot da tabela (texto literal, sem alert) e do console (nenhum erro XSS) |
| 3 | payload `<img src=x onerror=alert('xss2')>` em insight não executa alert | mesma sequência, mas trocar `insights[0]` por `<img src=x onerror=alert('xss2')>` | texto literal na lista `#tips`, sem alert | screenshot da lista `#tips` |
| 4 | tabela continua ordenável após troca | clicar nos cabeçalhos "Abertura", "Jogos", "Vitórias", "Brancas", "Pretas" | a tabela reordena corretamente; a ordem muda ou mantém consistência | anotação de clique e resultado |
| 5 | nenhum erro no console ao carregar `/` | abrir `http://localhost:5000` | console livre de erros vermelhos | screenshot do console (sem erros) |
| 6 | `ruff check .` e `pytest` passam | `py -m ruff check .` e `py -m pytest tests/test_frontend_security.py -q` | saída "passes" ou "green" | saída dos comandos |
| 7 | `/api/data?user=z0rnlucas&days=30` continua 200 com mesmo formato | `curl -s -o NUL -w "%{http_code}" "http://localhost:5000/api/data?user=z0rnlucas&days=30"` → `200` | código HTTP 200 e JSON com `summary`, `series`, `openings`, `insights` | saída `200` e trecho JSON |

### não citado, mas pode quebrar (regressão)

| # | caso | comando/ação | resultado esperado |
|---|---|---|---|
| 8 | página inicial sem usuário (sem `?user=` na URL) | abrir `http://localhost:5000` | página carrega, mostra campos vazios ou mensagem "Digite seu usuário do chess.com.", não quebra |
| 9 | tabela ordenável com usuários diferentes | sync outro usuário e testar cliques | ordenação funciona sem erros de `undefined` |

### bloco "como testar XSS"

1. `py app.py` e abra `http://localhost:5000`.
2. Abra o DevTools → **Network** → localize a requisição `/api/data` → botão direito → **Override content** (ou: salve a resposta e edite com um editor de texto).
3. Na resposta JSON, encontre `openings[0].name` e substitua por `"><img src=x onerror=alert('xss')>`.
4. Encontre `insights[0]` (ou o índice correspondente) e substitua por `<img src=x onerror=alert('xss2')>`.
5. Clique em **Reload** (ou recarregue a página).
6. Confirme que, na tabela e na lista `#tips`, o texto aparece **literal** (como caracteres normais) e **não** é renderizado como HTML.
7. Confirme que nenhum `alert` aparece e o console não tem mensagens de erro relacionadas a XSS.
8. Clique nos cabeçalhos da tabela para confirmar que a ordenação ainda funciona.

### o que não consigo verificar sozinho

- Execução visual real (alertas, renderização do UI) — depende de navegador e do usuário.
- Como pedir ao usuário: após rodar os passos acima, perguntar: "Ao recarregar a página com o payload XSS, o texto apareceu literal e não houve alert? O console mostrou algum erro vermelho?"

---

## prompt 2 — validação de entrada e erros HTTP

### critérios de aceite → casos de teste numerados

| # | caso de teste | comando / ação | resultado esperado | evidência |
|---|---|---|---|---|
| 1 | `GET /api/data?days=abc` → 400 JSON com mensagem | `curl -s -o NUL -w "%{http_code}" "http://localhost:5000/api/data?days=abc"` → `400` | código `400` e JSON `{"error": "..."}` | saída `400` e JSON |
| 2 | `GET /api/data` → 400; `GET /api/data?user=z0rnlucas&days=30` → 200 | `curl -s "http://localhost:5000/api/data?user=z0rnlucas&days=30" | py -m json.tool` → 200, chaves `summary`, `series`, `openings`, `insights` | `200` e JSON completo | saída `200` e JSON |
| 3 | `GET /api/data?user=a/b` → 400; `GET /api/data?user=z0rnlucas&time_class=foo` → 400 | mesmo padrão `curl` com `user=a/b` e `time_class=foo` | código `400` em ambos | saída `400` |
| 4 | `GET /api/nao-existe` → 404 JSON, não 500 | `curl -s -o NUL -w "%{http_code}\n" "http://localhost:5000/api/nao-existe"` → `404` | código `404` e JSON de erro (sem `type(e).__name__: e`) | saída `404` |
| 5 | exceção interna simulada → 500 com `"Erro interno. Tente novamente."`, sem classe nem `str(e)` | mock de erro no teste ou usar `curl` com endpoint que cause exceção genérica | código `500` e JSON `{"error": "Erro interno. Tente novamente."}` sem `type` ou traceback original | saída `500` e JSON |
| 6 | `GET /api/sync?user=usuario-que-nao-existe-xyz` → 404; JSON inválido do chess.com (mock) → 502, não 404 | `curl -s -o NUL -w "%{http_code}\n" "http://localhost:5000/api/sync?user=usuario-que-nao-existe-xyz"` → `404`; JSON inválido → `502` | códigos corretos | saída de códigos |

### não citado, mas pode quebrar (regressão)

| # | caso | comando/ação | resultado esperado |
|---|---|---|---|
| 7 | página inicial sem usuário | abrir `http://localhost:5000` | carrega sem quebrar; botão "Sincronizar" permanece desabilitado ou mensagem apropriada |
| 8 | tabela ordenável após sync com usuário inválido | sync usuário inexistente e tentar ordenar | não lança `JSError` no console |
| 9 | `/api/data` com usuário inexistente retorna 400 ou 404 adequado (não 500) | `curl -s -o NUL -w "%{http_code}" "http://localhost:5000/api/data?user=usuario-inexistente"` | código esperado (400 ou 404, não 500) |

### bloco "como testar XSS" (sem XSS, focado em validação)

Não há bloco XSS neste prompt. O foco é validação de parâmetros e códigos HTTP.

### o que não consigo verificar sozinho

- Simulação de exceção interna que responda 500 sem `str(e)` — precisa de código de mock no teste; perguntar ao usuário se consegue criar o cenário no `tests/test_api_errors.py`.
- JSON inválido do chess.com retornando 502 em vez de 404 — depende do mock; perguntar se o teste `test_api_errors.py` cobre isso.

---

## prompt 3 — SQLite: conexões, WAL, índices e transação

### critérios de aceite → casos de teste numerados

| # | caso de teste | comando / ação | resultado esperado | evidência |
|---|---|---|---|---|
| 1 | `with db() as c: pass` e, depois, `c.execute("SELECT 1")` levanta `sqlite3.ProgrammingError` (conexão fechada) | criar script rápido: `py -c "import sqlite3; c=sqlite3.connect('chess.db'); c.execute('SELECT 1'); c.close(); pass; # tentar usar c depois" ...` — ou testeunitário | após `c.close()`, tentar executar SQL levanta erro | saída de erro `ProgrammingError` |
| 2 | `PRAGMA journal_mode` retorna `wal` | `py -c "import sqlite3; c=sqlite3.connect('chess.db'); print(c.execute('PRAGMA journal_mode').fetchone()[0])"` | `wal` | saída `wal` |
| 3 | `PRAGMA busy_timeout` retorna `30000` | mesmo padrão do anterior | `30000` | saída `30000` |
| 4 | `PRAGMA user_version` = 1 e os dois índices aparecem em `PRAGMA index_list('games')` | `py -c "c=sqlite3.connect('chess.db'); print(c.execute('PRAGMA user_version').fetchone()[0]); print([r[1] for r in c.execute('PRAGMA index_list(games)'].fetchall()))"` | `user_version` = 1; lista contém os dois índices nomeados | saída dos valores |
| 5 | `EXPLAIN QUERY PLAN` da consulta `SELECT * FROM games WHERE user=? AND end_time>=? ORDER BY end_time` menciona `idx_games_user_end_time` | `py -c "c=sqlite3.connect('chess.db'); sql='SELECT * FROM games WHERE user=? AND end_time>=? ORDER BY end_time'; [print(r) for r in c.execute('EXPLAIN QUERY PLAN ' + sql, ('z0rnlucas', 0)).fetchall()]"` | plano de query contém `SEARCH games USING IDX_GAMES_USER_END_TIME (user=? AND end_time>=?)` | saída do plan |
| 6 | Dois `sync()` seguidos com `z0rnlucas` não duplicam partidas | 1. backup do db 2. `py app.py` 3. sync duas vezes 4. `SELECT count(*) FROM games WHERE user='z0rnlucas'` — mesmo número nas duas vezes | contagem idêntica entre o primeiro e o segundo sync | anotação da contagem; screenshot do terminal |
| 7 | `/api/data?user=z0rnlucas&days=30` responde 200 e tempo não cresce | `curl -s -o NUL -w "%{http_code}" "http://localhost:5000/api/data?user=z0rnlucas&days=30"` → `200`; repetir 5 vezes e medir `time_total` | `200` e tempos similares (não crescendo) | saída `200` e tempos `time_total` |

### não citado, mas pode quebrar (regressão)

| # | caso | comando/ação | resultado esperado |
|---|---|---|---|
| 8 | página inicial sem usuário | abrir `http://localhost:5000` | carrega sem JS error; campos vazios |
| 9 | tabela ordenável funciona com banco vazio (após reset) | apagar dados e recarregar | tabela aparece vazia, sem erro de "cannot read property sort of undefined" |
| 10 | `/api/data` com `time_class=all` retorna mesma estrutura | `curl -s "http://localhost:5000/api/data?user=z0rnlucas&days=30&time_class=all" | py -m json.tool` | JSON idêntico ao padrão |

### bloco "como testar WAL/índices"

1. Verificar os `PRAGMA` no terminal Python (como nos itens 2‑5 acima).
2. Fazer dois sync seguidos e conferir contagem de partidas (item 6).
3. Medir tempo de resposta de `/api/data` antes e depois de dois syncs (item 7).

### o que não consigo verificar sozinho

- Execução de dois sync no mesmo app.py sem reinicialização — depende do usuário rodar os comandos e reportar a contagem de partidas.
- `EXPLAIN QUERY PLAN` em produção com os dados reais — o usuário pode rodar o comando Python e confirmar a presença do índice.

---

## prompt 4 — sync resiliente e payload hostil

### critérios de aceite → casos de teste numerados

| # | caso de teste | comando / ação | resultado esperado | evidência |
|---|---|---|---|---|
| 1 | 429 com `Retry-After: 1` → pausa de 1 s e depois conclui | mockar servidor que retorna 429 com header `Retry-After: 1` primeiro; depois 200 | teste registra a espera de 1 s e o sync termina sucesso | saída do teste (log de espera) |
| 2 | JSON inválido do chess.com → 502, nunca 404 | mockar `requests.get` que retorna JSON inválido (ex.: `{malformed`) | `api_sync` responde `502 {"error": "Resposta inválida do chess.com."}` | código `502` e JSON |
| 3 | Partida sem `end_time` → `skipped=1`, demais entram | mockar sync com uma partida que tem `end_time` ausente nas `games` | `sync()` retorna `{"added": N, "skipped": 1, "months": M}`; partidas válidas inseridas; a inválida pula | JSON de retorno |
| 4 | Partida com nenhum username igual ao usuário → `skipped=1` | mockar partida onde `white.username` e `black.username` são diferentes do usuário normalizado | `sync()` conta em `skipped`; partida pula; resto continua | JSON de retorno |
| 5 | `/games/archives` 404 → 404 `UserNotFound` | mockar `get()` da archives que retorna 404 | `api_sync` responde `404 {"error": "Usuário não encontrado no chess.com"}` | código `404` e JSON |
| 6 | Banco repetido em menos de 60 s não baixa mês atual; `?force=1` baixa | 1. sync `z0rnlucas` 2. sync novamente em <60 s 3. sync `?force=1` | 2ª sync sem baixar mês atual (mesmo `months` count); 3ª sync com `force=1` baixa e incrementa | anotação de `months` e `added` em cada caso |
| 7 | `sync()` retorna `{"added": int, "skipped": int, "months": int}` e `api_sync` mantém `added`, adiciona `skipped` e `months` | `curl -s "http://localhost:5000/api/sync?user=z0rnlucas" | py -m json.tool` | JSON com as três chaves; `added` ≥ 0, `skipped` ≥ 0, `months` ≥ 0 | saída JSON |
| 8 | Nenhum `KeyError` chega ao cliente em payload incompleto | mockar partida faltando `code` ou `rating` | app não derruba; partida é contada em `skipped`; resposta 200 | console sem erros vermelhos; JSON de retorno |

### não citado, mas pode quebrar (regressão)

| # | caso | comando/ação | resultado esperado |
|---|---|---|---|
| 9 | página inicial sem usuário | abrir `http://localhost:5000` | carrega; campos vazios; botão sync permanece |
| 10 | `/api/data` continua retornando 200 com chaves esperadas após sync com payload hostil | sync com JSON inválido / partidas inválidas e depois `curl` em `/api/data` | 200 e JSON com `summary`, `openings`, `insights`, `series` |
| 11 | gráfico não quebra quando dados vêm de sync com partidas puladas | carregar página após sync com algumas `skipped` | canvas do chart.renderiza ou mostra "Gráfico indisponível" sem derrubar a tabela |

### bloco "como testar resiliente sync"

1. `py app.py`.
2. **429:** usar um teste pytest que mocka `requests.get` primeiro com 429 + `Retry-After: 1`, depois com 200; confirmar que o teste espera ~1 s e termina verde.
3. **JSON inválido:** mockar `requests.get` no `api_sync` path que retorna JSON inválido; conferir resposta `502` com mensagem "Resposta inválida do chess.com."
4. **Partida sem `end_time` / sem username:** mockar dados de partida incompletos no `sync()`; conferir retorno `{"added": N, "skipped": 1, "months": M}`.
5. **Repeated sync <60 s:** fazer dois `curl` consecutivos em `http://localhost:5000/api/sync?user=z0rnlucas`; conferir que o segundo tem `added=0` (ou menor) e o `months` não incrementa; depois `curl` com `?force=1` e confirmar que baixa.
6. **`KeyError`:** provocar partida com campo faltando; conferir que o app trata sem `KeyError` visível e retorna 200.

### o que não consigo verificar sozinho

- Mock completo das chamadas `requests.get` em `get()` e `api_sync` — depende da implementação do teste `tests/test_sync.py`; perguntar ao usuário se o pytest `test_sync.py` cobre os cenários 429, JSON inválido, partida sem `end_time`.
- Tempo real de pausa (1 s) em ambiente de teste — o usuário pode conferir o log do pytest.

---

## resumo — o que precisa do usuário

- Conferir visualmente os testes XSS (prompt 1) e reportar se o texto apareceu literal e não houve alert.
- Rodar os testes de validação HTTP (prompt 2) e reportar se os códigos 400/404/502 estão corretos.
- Executar dois sync seguidos e reportar a contagem de partidas (prompt 3, item 6).
- Rodar os testes de sync resiliente (prompt 4) e reportar se a pausa de 1 s ocorre no 429, se JSON inválido dá 502 e se sync repetido <60 s não baixa mês.
- Confirmar que a página inicial não quebra sem usuário (todos os prompts) e que `/api/data` continua 200 após syncs com payloads hostis.