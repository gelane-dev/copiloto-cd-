> **Nota (versão 2):** a interface agora é Next.js (`frontend/`); os tokens abaixo estão em
> `frontend/src/app/globals.css`. As menções ao Streamlit descrevem a versão 1.

---
name: Copiloto do CD
description: Painel de turno de um centro de distribuição de moda, lido como a ficha interna de uma maison.
colors:
  fundo: "#FAF8F4"
  cartao: "#FFFFFF"
  tinta: "#141414"
  tinta-2: "#5E5850"
  areia: "#C8B89A"
  areia-clara: "#EFE8DC"
  linha: "#E6DDCD"
  borda-widget: "#DDD3C2"
  destaque: "#2C3E5C"
  risco: "#A8322D"
  no-prazo: "#2A9D7A"
  no-prazo-texto: "#1F6F57"
typography:
  display:
    fontFamily: "Bodoni Moda, Didot, Bodoni 72, Georgia, serif"
    fontSize: "2.6rem"
    fontWeight: 500
    lineHeight: 1.2
    letterSpacing: "-0.01em"
  kpi-figure:
    fontFamily: "Hanken Grotesk, system-ui, sans-serif"
    fontSize: "2.5rem"
    fontWeight: 600
    lineHeight: 1.1
    letterSpacing: "-0.02em"
  kpi-figure-text:
    fontFamily: "Bodoni Moda, Didot, Bodoni 72, Georgia, serif"
    fontSize: "2rem"
    fontWeight: 500
    lineHeight: 1.1
    letterSpacing: "-0.01em"
  headline:
    fontFamily: "Bodoni Moda, Didot, Bodoni 72, Georgia, serif"
    fontSize: "1.55rem"
    fontWeight: 500
    letterSpacing: "-0.005em"
  frase:
    fontFamily: "Bodoni Moda, Didot, Bodoni 72, Georgia, serif"
    fontSize: "1.45rem"
    fontWeight: 400
    lineHeight: 1.35
  body:
    fontFamily: "Hanken Grotesk, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    fontFeature: "tnum"
  body-lead:
    fontFamily: "Hanken Grotesk, system-ui, sans-serif"
    fontSize: "1.02rem"
    fontWeight: 400
    lineHeight: 1.6
  tab:
    fontFamily: "Hanken Grotesk, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 500
  label:
    fontFamily: "Hanken Grotesk, system-ui, sans-serif"
    fontSize: "0.85rem"
    fontWeight: 500
  caption:
    fontFamily: "Hanken Grotesk, system-ui, sans-serif"
    fontSize: "0.82rem"
    fontWeight: 400
  chart-time:
    fontFamily: "Bodoni Moda, Georgia, serif"
    fontSize: "16px"
    fontWeight: 400
  chart-carrier:
    fontFamily: "Hanken Grotesk, system-ui, sans-serif"
    fontSize: "13px"
    fontWeight: 400
rounded:
  base: "4px"
spacing:
  page-y: "4rem"
  page-x-mobile: "1rem"
  section-top: "2.25rem"
  tab-panel-top: "1.75rem"
  tab-gap: "2rem"
  card-gap: "1rem"
  card-gap-mobile: "0.6rem"
  column-gap-mobile: "0.75rem"
components:
  kpi-card:
    backgroundColor: "{colors.cartao}"
    textColor: "{colors.tinta}"
    rounded: "{rounded.base}"
    padding: "1.25rem 1.4rem 1.1rem"
  kpi-card-mobile:
    padding: "0.85rem 1rem"
  resumo-block:
    backgroundColor: "{colors.cartao}"
    textColor: "{colors.tinta}"
    typography: "{typography.body-lead}"
    rounded: "{rounded.base}"
    padding: "1.25rem 1.5rem"
    width: "75ch"
  button-download:
    backgroundColor: "{colors.destaque}"
    textColor: "{colors.cartao}"
    rounded: "{rounded.base}"
  button-download-hover:
    backgroundColor: "{colors.tinta}"
    textColor: "{colors.cartao}"
  button-copy:
    backgroundColor: "{colors.fundo}"
    textColor: "{colors.tinta}"
    rounded: "{rounded.base}"
    padding: "0.6rem 1.1rem"
  button-copy-hover:
    backgroundColor: "{colors.areia-clara}"
  tab-selected:
    textColor: "{colors.tinta}"
    typography: "{typography.tab}"
  tab-indicator:
    backgroundColor: "{colors.destaque}"
    height: "2px"
---

# Design System: Copiloto do CD

## Overview
**Creative North Star: "A Ficha da Maison"**

Uma tela de controle de centro de distribuição que se lê como a ficha interna de uma casa de moda: calma, exata, com o espaço em branco fazendo a hierarquia. O chão é off-white quente, a tinta é quase preta, a areia aparece só em filetes e na barra lateral, e um único azul-tinta discreto marca a ação principal e a aba selecionada. A Bodoni Moda fica nos títulos; números (KPIs e horários do gráfico) usam Hanken Grotesk 600 com algarismos tabulares, porque o traço fino da Bodoni não se lê de longe. Antes de qualquer número, a faixa "Agora" diz a decisão do momento.

O sistema recusa o padrão da categoria: o painel SaaS cinza com gradientes azuis, ícones em ladrilhos e cores de status espalhadas. Aqui a cor só aparece quando carrega significado operacional: vermelho é "em risco", verde é "no prazo", e mais nada. A leitura do risco vem antes de tudo: data do dia, três números, resumo, depois o resto.

A peça-assinatura é o gráfico de risco por corte desenhado como a ordem de entrada de um desfile: uma linha por horário de corte e transportadora, o horário em Bodoni, o nome ao lado, e a barra empilhada no prazo / em risco ocupando a largura inteira abaixo.

**Key Characteristics:**
- Off-white, tinta e areia; um só destaque azul-tinta (#2C3E5C).
- Serifada de alto contraste só para título, títulos de seção, título da faixa "Agora", valor em palavra (etapa) e frase do simulador. Número nunca vai na serifada.
- Filetes de 1px no lugar de sombras e caixas pesadas; cantos de 4px.
- Vermelho e verde reservados ao estado do pedido; nenhuma outra cor semântica.
- Interface inteira em pt-BR, sem emojis, sem marcas reais.

## Colors
Paleta sóbria de papel e tinta, com um azul de caneta-tinteiro e duas cores de estado que nunca se emprestam a outra função.

### Primary
- **Azul-tinta** (#2C3E5C): ação principal (botões de baixar Excel), sublinhado de 2px da aba selecionada, links, anel de foco. Nunca em texto corrido nem em dados.

### Neutral
- **Fundo off-white** (#FAF8F4): chão da página e fundo do gráfico.
- **Cartão branco** (#FFFFFF): superfície dos cartões de indicador e do bloco de resumo, para que se destaquem do chão sem sombra.
- **Tinta** (#141414): texto principal, números de indicador neutros, horários do gráfico, hover dos botões de download.
- **Tinta secundária** (#5E5850): rótulos, notas, legendas, nomes de transportadora, eixos do gráfico, abas não selecionadas.
- **Areia** (#C8B89A): filete sob o cabeçalho; só como linha.
- **Areia clara** (#EFE8DC): barra lateral, cabeçalho de tabelas, hover do botão de copiar, seleção de texto.
- **Linha** (#E6DDCD): bordas de cartões, tabelas e da lista de abas.
- **Borda de widget** (#DDD3C2): bordas dos widgets nativos do Streamlit (entradas, expansores), via tema.

### Estado
- **Em risco** (#A8322D): número e nota em destaque do cartão em risco, segmento "Em risco" do gráfico, célula "Em risco" nas tabelas.
- **No prazo** (#2A9D7A para áreas, #1F6F57 para texto): segmento "No prazo" do gráfico; o tom escuro é usado sempre que o verde vira texto (cartão sem risco, célula "No prazo"), para manter contraste legível.

### Named Rules
**The Two Signals Rule.** Vermelho só para "em risco", verde só para "no prazo". Uma contagem em risco maior que zero é sempre vermelha, em qualquer cartão. Melhora, ganho ou valor protegido se mostra por sinal e palavra ("Valor protegido", "-12 pedidos"), nunca em verde.

**The One Ink Rule.** O azul-tinta é o único destaque. Se aparece um segundo acento, ou o azul aparece em dado, está errado.

## Typography
**Display Font:** Bodoni Moda (com Didot, Bodoni 72, Georgia), peso 500, carregada do Google Fonts com eixo óptico. Alto contraste de moda, usado com parcimônia.
**Body Font:** Hanken Grotesk (com system-ui), pesos 400 a 700, base de 16px, algarismos tabulares em toda a página (`font-variant-numeric: tabular-nums`).

### Hierarchy
- **Display** (Bodoni 500, 2.6rem, 1.2, −0.01em; 2rem no celular): só o nome "Copiloto do CD" no cabeçalho.
- **KPI Figure** (Hanken Grotesk 600, 2.5rem, 1.1, −0.02em, tabular; 1.9rem no celular): o número de cada cartão. Quando o valor é palavra (etapa), usa Bodoni 500 a 2rem.
- **Headline** (Bodoni 500, 1.55rem, −0.005em, 2.25rem acima): títulos de seção (`st.subheader`) e títulos da barra lateral.
- **Frase** (Bodoni 400, 1.45rem, 1.35, até 60ch, `text-wrap: balance`; 1.2rem no celular): a frase-resultado do simulador "E se".
- **Body Lead** (Hanken 400, 1.02rem, 1.6, até 75ch): texto do resumo e do relatório.
- **Tab** (Hanken 1rem, 500 tinta secundária; 600 tinta quando selecionada).
- **Label** (Hanken 500, 0.85rem, tinta secundária): rótulos e notas dos cartões, sempre em caixa normal.
- **Caption** (Hanken 0.82rem, tinta secundária): origem do texto (IA ou modelo pronto) e legendas de capacidade.
- **Chart Time / Chart Carrier** (Bodoni 16px tinta / Hanken 13px tinta secundária): horário e transportadora de cada linha do gráfico.

### Named Rules
**The Serif Is Scarce Rule.** Bodoni Moda só no título, títulos de seção, números dos cartões, frase do simulador e horários do gráfico. Rótulos, botões, tabelas e texto corrido são sempre Hanken Grotesk.

**The Sentence Case Rule.** Rótulos em caixa normal, sem caixa-alta espaçada e sem sobretítulos acima dos títulos.

## Layout
Coluna única centrada com largura máxima de 1240px e respiro vertical de 4rem (3.5rem no topo e 1rem nas laterais em até 640px). Cabeçalho em linha: título à esquerda, data por extenso à direita, alinhados pela linha de base, filete de areia abaixo. Abas de texto logo abaixo, com 2rem entre elas (1.25rem e rolagem horizontal no celular) e 1.75rem até o conteúdo.

Os cartões de indicador formam uma grade `auto-fit` com mínimo de 200px e 1rem de vão (0.6rem no celular), três ou quatro por linha no notebook, empilhados no celular. Seções se separam por 2.25rem acima de cada título. Colunas do Streamlit usam `gap="large"`; no celular o vão entre colunas empilhadas cai para 0.75rem. As entradas do plano ficam num expansor fechado por padrão acima dos cartões, com o resumo das escolhas no próprio rótulo. Os botões de copiar e baixar ficam lado a lado em um contêiner horizontal.

Ponto de quebra único: 640px.

## Elevation & Depth
Plano, com camadas tonais: o cartão branco sobre o chão off-white, contornado por filete, faz o trabalho da profundidade.

**Shadow Vocabulary:**
- `0 1px 2px rgba(20, 20, 20, .04)`: só nos cartões de indicador, quase imperceptível.

**The Hairline Rule.** Separação se faz com filete de 1px (areia sob o cabeçalho, linha nos cartões e tabelas), nunca com sombra maior que a dos cartões.

## Shapes
Cantos quase retos de 4px em tudo que tem caixa: cartões, bloco de resumo, tabelas, botões, widgets (tema `baseRadius` e `buttonRadius`). Bordas de 1px. As barras do gráfico são retangulares, 12px de altura, separadas entre segmentos por um traço de 2px da cor do fundo.

## Components

### Cartão de indicador
Uma ficha: rótulo pequeno, número grande em Bodoni, nota curta. Fundo branco, filete de linha, 4px, padding 1.25rem 1.4rem 1.1rem (0.85rem 1rem no celular). Tom "risco" pinta número e nota destacada de vermelho; tom "prazo" usa o verde de texto. Sem ícone, sem seta, sem sobretítulo.

### Bloco de resumo
Texto da IA ou do modelo pronto em Hanken 1.02rem/1.6, fundo branco, filete, 4px, padding 1.25rem 1.5rem, largura até 75ch, quebras preservadas. Abaixo, uma legenda em tinta secundária diz de onde veio o texto.

### Botões
- **Baixar (primário):** fundo azul-tinta, texto branco, peso 600, 4px; hover em tinta. Usado nos downloads de Excel.
- **Copiar (secundário):** fundo off-white, borda de 1px tinta, texto tinta, Hanken 600 14px, padding 0.6rem 1.1rem; hover em areia clara; foco com contorno de 2px azul-tinta e 2px de afastamento; troca o rótulo para "Copiado" por 2s.
- **Botões nativos:** peso 600, 4px, cores do tema.

### Abas
Só texto, sem fundo. Selecionada em tinta 600 com sublinhado de 2px azul-tinta; demais em tinta secundária 500. Lista sobre filete de linha.

### Entradas e controles
Widgets nativos do Streamlit tingidos pelo tema (destaque azul-tinta, bordas #DDD3C2). Sliders com valores decimais usam `select_slider` com formatação pt-BR (vírgula decimal).

### Tabelas
`st.dataframe` com borda de linha e 4px, cabeçalho em areia clara, números formatados em pt-BR sem perder a ordenação; a coluna de situação pinta só "Em risco" (vermelho 600) e "No prazo" (verde de texto).

### Ordem de entrada por corte (assinatura)
Gráfico Altair sobre fundo off-white, sem grade, sem domínio, sem marcas de eixo, 4 divisões no eixo de pedidos. Cada linha: horário em Bodoni 16px tinta, transportadora em Hanken 13px tinta secundária, e abaixo uma barra de 12px em largura total, empilhada no prazo (verde) e em risco (vermelho). A contagem em risco aparece em Hanken 600 12px tinta à direita da barra. Legenda no topo, horizontal, quadrados. Altura de 40px + 52px por linha. Uma tabela equivalente fica num expansor "Ver em tabela".

## Do's and Don'ts

### Do:
- **Do** manter o off-white (#FAF8F4) como chão e o branco (#FFFFFF) só para cartões e blocos de texto.
- **Do** usar o azul-tinta (#2C3E5C) apenas para ação principal, aba selecionada, links e foco.
- **Do** pintar de vermelho (#A8322D) toda contagem em risco maior que zero, e usar #1F6F57 quando o verde for texto.
- **Do** mostrar melhora por sinal e palavra ("Valor protegido", "-12 pedidos").
- **Do** compor números de indicador em Bodoni Moda 500 e todo texto de interface em Hanken Grotesk com algarismos tabulares.
- **Do** escrever toda a interface em pt-BR, com números no formato brasileiro (1.234,56; R$).
- **Do** separar com filetes de 1px e cantos de 4px.

### Don't:
- **Don't** usar vermelho ou verde para qualquer coisa além de "em risco" e "no prazo", nem verde para indicar melhora.
- **Don't** usar emojis, ícones decorativos ou ladrilhos de ícone.
- **Don't** citar logos, nomes ou cores de empresas reais; marcas e transportadoras são fictícias.
- **Don't** adicionar sombras além de `0 1px 2px rgba(20, 20, 20, .04)` nos cartões, nem gradientes.
- **Don't** usar rótulos em caixa-alta espaçada ou sobretítulos acima dos títulos.
- **Don't** introduzir um segundo acento de cor nem estender a Bodoni a rótulos, botões ou tabelas.
- **Don't** pôr grade de fundo no gráfico de risco por corte.


## Atualização (dezembro/2026): revisão de UX

Feita com as skills ui-ux-pro-max (regras de prioridade 1 a 6), design-system (tokens em três camadas) e ui-styling.

- **Faixa "Agora"** (`.cd-agora`, regra em `copiloto_cd/decisao.py`, testada): rótulo em caixa alta (Ação agora / Atenção / Tudo certo; no relatório, Para o próximo turno / Turno na meta), título em Bodoni e detalhe com os números. A borda esquerda de 4px usa o tom: vermelho = risco, âmbar #8A5A12 = atenção, verde = no prazo. O rótulo escrito garante que a cor nunca é a única pista.
- **Linha de estado** (`.cd-status`) abaixo do título: hora de referência, origem dos dados e IA ativa (ponto verde = ativo, areia = desligado).
- **Tokens em três camadas** no `:root`: primitivos (`--c-*`, `--f-*`, `--esp-1..7` em escala de 4/8px), semânticos (`--fundo`, `--superficie`, `--risco`, `--atencao`…) e de componente (`--kpi-valor`, `--agora-titulo`, `--foco`).
- **Interação:** foco visível de 2px no azul-tinta, `cursor: pointer`, botões e expansores com no mínimo 44px de altura, transições de 150ms e `prefers-reduced-motion` respeitado.
- **Simulador:** sem mudança nos controles, mostra só uma instrução (`.cd-vazio`); com mudança, a frase e os três cartões, e a tabela por corte fica recolhida.
- **Recusado:** a paleta sugerida pela busca da skill para "painel de operações" (verde de terminal em fundo escuro, Fira Code), por não combinar com o público de um grupo de moda.

## Atualização (dezembro/2026): linguagem editorial de moda

Pedido: "mais cara de grupo de moda". Sem logo, nome ou cores oficiais de nenhuma empresa real; a referência é a linguagem editorial das casas de moda brasileiras, a mesma da apresentação em PDF do projeto.

- **Faixa preta de ponta a ponta** no topo (`.cd-masthead`): sobretítulo "Centro de distribuição · operação do dia" e a data em caixa alta espaçada, "Copiloto do CD" em Bodoni 400 branca (3.4rem), subtítulo em Bodoni itálico e a linha de estado sob um filete #3A3733.
- **Sobretítulo** (`.cd-sobre`): 0.72rem, 600, espaçamento 0.2em, caixa alta. Usado na faixa preta, nos cartões e acima de cada título de seção.
- **Seções** (`visual.secao(sobre, titulo)`): filete preto de 1px, sobretítulo (Leitura da IA, Cortes de hoje, Cenários, Prioridade, Para enviar, Etapas, Ritmo) e título em Bodoni 400 a 2rem.
- **Cartões abertos**: sem fundo nem caixa, só um filete preto em cima, como as colunas de números da apresentação. Números em Hanken Grotesk 600 a 3rem.
- **Cantos retos** em tudo (raio 0). Papel #F4F1EC, linhas #D9D0C2, ação principal em preto (#111111) no lugar do azul-tinta.
- **Abas** em caixa alta espaçada com sublinhado preto. Seletores da versão nova do Streamlit: `[role="tablist"]`, `[data-testid="stTab"]`, `.react-aria-SelectionIndicator`.
- **Botões de ação** (baixar, perguntar) pretos, em caixa alta espaçada. Botões secundários (perguntas de exemplo) com borda preta e texto normal, porque caixa alta em frase longa atrapalha a leitura.
- **Resumo da IA** sem caixa: só um filete preto à esquerda, com 70 caracteres por linha.
