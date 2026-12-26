# ChessMetrics · 5 protótipos de redesign

Estes arquivos são só para escolher um visual. Nenhum arquivo do projeto (`index.html`, `static/`) foi alterado.

- Cada conceito tem 4 telas: **home**, **espera** (primeira carga com minijogo), **perfil** e **review**.
- As imagens estão em `png/<conceito>-<tela>.png`, todas com 1440 px de largura.
- O HTML de cada conceito abre no navegador. Para ver cada tela, use `#home`, `#espera`, `#perfil` ou `#review` no fim do endereço.
- Para comparar tudo de uma vez, abra `galeria.html`.
- Os números nas telas são **dados de exemplo** (aproximados de z0rnlucas), apenas ilustrativos.

| # | Conceito | Ideia em uma frase |
|---|---|---|
| 1 | Súmula | O app como um caderno de súmulas de torneio: papel, tinta e correção em caneta vermelha. |
| 2 | Salão | Um clube de xadrez à noite: feltro verde, latão e luz de abajur sobre o tabuleiro. |
| 3 | Telemetria | Painel de corrida brutalista: grade visível, números enormes e um único verde-lima de alerta. |
| 4 | Bauhaus | Seu jogo desmontado em círculo, quadrado e triângulo, com papel claro e um azul cobalto. |
| 5 | Arcade | Fliperama 8-bit: high scores, barras de vida e um cavalo em pixel art. |

---

## 1 · Súmula
- **Arquivos:** `p1-sumula.html` e `png/p1-sumula-*.png`.
- **Paleta:**
  - 60% papel `#F2ECDF`
  - 30% kraft `#DCD2BE` e `#E7DFCF`, com tinta `#1E2A2F` e `#56605F`
  - 10% caneta vermelha `#C23B22`
  - Tabuleiro `#EFE6D2` / `#B39F7C`
- **Tipografia:**
  - Fraunces 500/700/900 e itálico, para títulos
  - IBM Plex Sans 400/500/600, para o texto
  - IBM Plex Mono 500/600, para a notação
- **Ícones:** SVG próprio, traço 1,5 com pontas arredondadas.
- **Elemento-assinatura:** uma súmula inclinada com anotações em caneta vermelha (`?!`, `!`), e régua pautada ao fundo.
- **Minijogo:** "Qual é a casa?". Uma casa do tabuleiro, sem coordenadas, fica marcada, e você escolhe o nome dela entre 4 opções. Mostra acertos, sequência e tempo médio.

## 2 · Salão
- **Arquivos:** `p2-salao.html` e `png/p2-salao-*.png`.
- **Paleta:**
  - 60% feltro `#0F1A16`
  - 30% mesa `#1B2B25` e `#233830`, com marfim `#EDE6D6` no texto
  - 10% latão `#C9A45C`
  - Tabuleiro `#D9CBA6` / `#3E6B55`
- **Tipografia:** DM Serif Display 400 e itálico, para títulos; Manrope 400/500/700/800, para o texto.
- **Ícones:** SVG próprio, traço fino 1,4.
- **Elemento-assinatura:** tabuleiro em perspectiva sob luz de abajur, e molduras art déco com cantos de latão.
- **Minijogo:** "Relógio de reflexo". Um relógio de xadrez em contagem regressiva some da tela, e você aperta quando acha que chegou a 0:00,0. Mostra o melhor erro, as tentativas e o nível.

## 3 · Telemetria
- **Arquivos:** `p3-telemetria.html` e `png/p3-telemetria-*.png`.
- **Paleta:**
  - 60% grafite `#111111`
  - 30% chumbo `#1E1E1E` e linhas `#2E2E2E`, com texto `#F2F2EE`
  - 10% lima `#D4FF3A`
  - Erro em `#FF6B57`, só em quedas
  - Tabuleiro `#CFCFC7` / `#55554F`
- **Tipografia:**
  - Archivo Black, para títulos
  - Archivo 400/500/700, para o texto
  - JetBrains Mono 400/600/800, para dados e rótulos
- **Ícones:** SVG próprio, traço 2 com pontas quadradas.
- **Elemento-assinatura:** grade de 120 px visível no fundo, faixa de cotações (ticker), "35%" gigante na espera e mapa de atividade.
- **Minijogo:** "Rota do cavalo". Você leva o cavalo até a casa ALVO com o menor número de saltos, e os saltos possíveis aparecem como pontos.

## 4 · Bauhaus
- **Arquivos:** `p4-bauhaus.html` e `png/p4-bauhaus-*.png`.
- **Paleta:**
  - 60% papel `#F2EFE8`
  - 30% branco `#FFFFFF` nos cartões, com tinta `#141414`
  - 10% cobalto `#1F4FD8`
  - Tabuleiro `#F7F4EC` / `#C9C2B2`
- **Tipografia:** Unbounded 500/700/800, para títulos; Work Sans 400/500/600, para o texto.
- **Ícones:** formas geométricas próprias (círculo, quadrado, triângulo), traço 2 com pontas retas.
- **Elemento-assinatura:** composição com rei, peão e cavalo feitos de formas primárias; o "o" da manchete é um círculo cobalto; gráficos são anéis e semicírculos.
- **Minijogo:** "Monte a posição". A posição aparece por 5 s, e depois você recoloca as peças que faltam nas casas tracejadas. Treina memória visual.

## 5 · Arcade
- **Arquivos:** `p5-arcade.html` e `png/p5-arcade-*.png`.
- **Paleta:**
  - 60% azul-noite `#0B1E2D`
  - 30% azul-console `#12324A` e `#1A4462`, com texto `#E8F1F8`
  - 10% âmbar `#FFB703`
  - Laranja `#FB5607` só para erro; azul-claro `#8ECAE6` para alta
  - Tabuleiro `#CFE3EE` / `#3A6F96`
- **Tipografia:**
  - Silkscreen 400/700, para títulos e rótulos em pixel
  - Rubik 400/500/700, para o texto, os nomes de usuário e a notação dos lances
  - Silkscreen é toda em maiúsculas e confundiria `c6` com `C6`, por isso não é usada na notação.
- **Ícones:** SVG próprio, traço 2,2 com pontas quadradas e sem suavização (crispEdges).
- **Elemento-assinatura:**
  - Molduras com borda de pixel e sombra deslocada.
  - Cavalo, peão e rei desenhados em pixel art própria.
  - Ratings em forma de tabela de "high scores".
  - Na review, a precisão aparece como barras de vida (P1 contra P2).
- **Minijogo:** "Chuva de peões". Você move o rei com ← → e pega os peões dourados que caem, com pontos, vidas e nível.

---

## Origem e licença dos recursos
| Recurso | Origem | Licença |
|---|---|---|
| Peças do tabuleiro (`assets/pieces/*.svg`) | Conjunto "cburnett" de Colin M.L. Burnett, via Wikimedia Commons. Já são usadas no projeto. | CC BY-SA 3.0 (exige crédito) |
| Ícones (`assets/proto.js`) | Desenhados para estes protótipos | Próprios |
| Ilustrações (composição Bauhaus, pixel art, relógio, logos) | Desenhadas em SVG/CSS para estes protótipos | Próprias |
| Fontes Fraunces, IBM Plex, DM Serif Display, Manrope, Archivo, JetBrains Mono, Unbounded, Work Sans, Silkscreen, Rubik | Google Fonts | SIL Open Font License 1.1 |

Não há fotos nem imagens geradas por IA. As ilustrações PNG que estão hoje em `static/` não foram usadas.

## Observações para a implementação (após a escolha)
- As fontes vêm do Google Fonts e precisam de `crossorigin="anonymous"` por causa dos cabeçalhos COOP/COEP do projeto.
- Os minijogos são maquetes estáticas. O escolhido seria feito em JS puro, sem bibliotecas novas, aparecendo só na primeira sincronização.
- Pode-se combinar: por exemplo, a paleta de um conceito com o minijogo de outro.
