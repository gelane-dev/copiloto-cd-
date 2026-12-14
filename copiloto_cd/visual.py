"""Visual do Copiloto do CD: CSS, cabeçalho, cartões de indicadores e gráfico de risco por corte.

Paleta: off-white, preto e areia, com azul-tinta discreto de destaque.
Vermelho só para "em risco"; verde só para "no prazo".
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from html import escape

import altair as alt
import pandas as pd

FUNDO = "#F4F1EC"
TINTA = "#141414"
TINTA_2 = "#5F5953"
AREIA = "#C8B89A"
AREIA_CLARA = "#EFE8DC"
LINHA = "#D9D0C2"
DESTAQUE = "#111111"  # ação principal em preto, como numa ficha de coleção
RISCO = "#A8322D"
NO_PRAZO = "#2A9D7A"
NO_PRAZO_TEXTO = "#1F6F57"
ATENCAO = "#8A5A12"  # âmbar escuro: "atenção" (contraste 6:1 no branco); nunca usado como série de gráfico
SERIFADA = "Bodoni Moda"
SEM_SERIFA = "Hanken Grotesk"

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
         "setembro", "outubro", "novembro", "dezembro"]
DIAS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]

CSS = f"""
<style>
:root {{
  /* 1. Primitivos: valores crus */
  --c-papel: {FUNDO}; --c-branco: #FFFFFF; --c-preto: {TINTA}; --c-grafite: {TINTA_2};
  --c-areia-500: {AREIA}; --c-areia-100: {AREIA_CLARA}; --c-areia-200: {LINHA};
  --c-tinta-azul: {DESTAQUE}; --c-vermelho: {RISCO}; --c-verde: {NO_PRAZO_TEXTO}; --c-ambar: {ATENCAO};
  --f-serif: "{SERIFADA}", "Didot", "Bodoni 72", Georgia, serif;
  --f-sans: "{SEM_SERIFA}", system-ui, -apple-system, "Segoe UI", sans-serif;
  --esp-1: 4px; --esp-2: 8px; --esp-3: 12px; --esp-4: 16px; --esp-5: 24px; --esp-6: 32px; --esp-7: 48px;
  --raio: 0; --t-rapida: 150ms; --t-media: 220ms;

  /* 2. Semânticos: o papel de cada cor */
  --fundo: var(--c-papel); --superficie: var(--c-branco); --tinta: var(--c-preto); --tinta-2: var(--c-grafite);
  --linha: var(--c-areia-200); --areia: var(--c-areia-500); --areia-clara: var(--c-areia-100);
  --destaque: var(--c-tinta-azul); --risco: var(--c-vermelho); --prazo: var(--c-verde); --atencao: var(--c-ambar);
  --serif: var(--f-serif); --sans: var(--f-sans);

  /* 3. Componentes */
  --kpi-valor: 3rem; --agora-titulo: 2.1rem; --foco: 2px solid var(--destaque);
}}
.block-container {{ padding-top: 0; padding-bottom: 5rem; max-width: 1240px; }}
[data-testid="stMain"] {{ overflow-x: hidden; }}
[data-testid="stHeader"] {{ background: #111 !important; }}
[data-testid="stHeader"] button, [data-testid="stHeader"] [data-testid="stIconMaterial"],
[data-testid="stHeader"] button span {{ color: #D8D0C4 !important; }}
[data-testid="stSidebarCollapsedControl"] button, [data-testid="stExpandSidebarButton"] {{ color: #fff; }}
[data-testid="stSidebarCollapsedControl"] svg, [data-testid="stExpandSidebarButton"] svg {{ fill: #fff; color: #fff; }}

/* Rótulo editorial: caixa alta, espaçada, pequena (o "sobretítulo" das fichas de moda) */
.cd-sobre {{ font-family: var(--sans); font-size: .72rem; font-weight: 600; letter-spacing: .2em;
  text-transform: uppercase; color: var(--tinta-2); }}

/* Faixa preta do topo, de ponta a ponta (como a capa da apresentação) */
.cd-masthead {{ background: #111; color: #fff; margin: 0 calc(50% - 50vw) 0; padding: 4.5rem calc(50vw - 50%) 2rem; }}
.cd-masthead .linha-1 {{ display: flex; justify-content: space-between; gap: 1rem; flex-wrap: wrap; }}
.cd-masthead .cd-sobre {{ color: #A49C92; }}
.cd-masthead .cd-titulo {{ font-family: var(--serif); font-weight: 400; font-size: 3.4rem; line-height: 1.05;
  letter-spacing: -0.015em; margin: 1.75rem 0 .5rem; color: #fff; }}
.cd-masthead .cd-sub {{ font-family: var(--serif); font-style: italic; font-size: 1.15rem; color: #D8D0C4; margin: 0; }}
.cd-masthead .cd-status {{ border-top: 1px solid #3A3733; margin-top: 2rem; padding-top: 1rem; color: #A49C92; }}
.cd-masthead .cd-status strong {{ color: #fff; }}

/* Título de seção: sobretítulo + Bodoni grande + filete */
.cd-secao {{ margin: 3.5rem 0 1.25rem; padding-top: 1rem; border-top: 1px solid var(--tinta); }}
.cd-secao h2 {{ font-family: var(--serif) !important; font-weight: 400 !important; font-size: 2rem !important;
  line-height: 1.15 !important; letter-spacing: -0.01em; margin: .5rem 0 0 !important; padding: 0 !important;
  color: var(--tinta); }}
::selection {{ background: var(--areia-clara); color: var(--tinta); }}
html {{ font-variant-numeric: tabular-nums; }}

/* Cabeçalho */
.cd-cabecalho {{ display: flex; align-items: baseline; justify-content: space-between; gap: 1rem;
  flex-wrap: wrap; padding-bottom: 1rem; border-bottom: 1px solid var(--areia); margin-bottom: .25rem; }}
.cd-cabecalho .cd-titulo {{ font-family: var(--serif); font-weight: 500; font-size: 2.6rem; line-height: 1.2;
  letter-spacing: -0.01em; margin: 0; padding: 0; color: var(--tinta); }}
.cd-cabecalho .cd-data {{ color: var(--tinta-2); font-size: .95rem; }}
.cd-cabecalho .cd-data strong {{ color: var(--tinta); font-weight: 600; }}

/* Abas (Streamlit 1.5x: stTab + react-aria): caixa alta espaçada, sublinhado preto */
[role="tablist"] {{ gap: 2.5rem !important; border-bottom: 1px solid var(--linha); margin-top: 1.5rem; }}
[data-testid="stTab"] {{ padding: 0 0 .9rem !important; cursor: pointer; }}
[data-testid="stTab"] p {{ font-size: .78rem !important; font-weight: 600 !important; letter-spacing: .18em !important;
  text-transform: uppercase !important; color: var(--tinta-2) !important; }}
[data-testid="stTab"][aria-selected="true"] p {{ color: var(--tinta) !important; }}
[data-testid="stTab"]:hover p {{ color: var(--tinta) !important; }}
.react-aria-SelectionIndicator {{ background: var(--tinta) !important; height: 2px !important; }}
[role="tabpanel"] {{ padding-top: 1.75rem; }}

/* Títulos de seção */
.stMarkdown h2, .stMarkdown h3, [data-testid="stHeading"] h2, [data-testid="stHeading"] h3 {{
  font-family: var(--serif); font-weight: 500; letter-spacing: -0.005em; }}
[data-testid="stHeading"] h3 {{ font-size: 1.55rem; margin-top: 2.25rem; }}

/* Cartões de indicadores */
.cd-kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem 2.5rem;
  margin: .25rem 0 1.25rem; }}
.cd-kpi {{ background: transparent; border: 0; border-top: 1px solid var(--tinta); border-radius: 0;
  padding: 1rem 0 .25rem; }}
.cd-kpi .rotulo {{ font-size: .72rem; color: var(--tinta-2); font-weight: 600; letter-spacing: .18em;
  text-transform: uppercase; }}
/* Números em sans com algarismos tabulares: a Bodoni tem traço fino demais para ler número de longe. */
.cd-kpi .valor {{ font-family: var(--sans); font-size: var(--kpi-valor); line-height: 1.1; font-weight: 600;
  color: var(--tinta); margin-top: .35rem; letter-spacing: -0.02em; overflow-wrap: anywhere;
  font-variant-numeric: tabular-nums lining-nums; }}
.cd-kpi .valor.texto {{ font-family: var(--serif); font-weight: 500; font-size: 2rem; letter-spacing: -0.01em; }}
.cd-kpi .nota {{ font-size: .85rem; color: var(--tinta-2); margin-top: .35rem; }}
.cd-kpi.risco .valor, .cd-kpi.risco .nota strong {{ color: var(--risco); }}
.cd-kpi.prazo .valor, .cd-kpi.prazo .nota strong {{ color: var(--prazo); }}

/* Estado do sistema, logo abaixo do título: hora de referência, origem dos dados e IA ativa */
.cd-status {{ display: flex; flex-wrap: wrap; gap: var(--esp-2) var(--esp-5); margin: var(--esp-3) 0 0; padding: 0; font-size: .875rem; color: var(--tinta-2); }}
.cd-status > span {{ display: inline-flex; align-items: center; gap: var(--esp-2); }}
.cd-status > span::before {{ content: ""; width: 6px; height: 6px; border-radius: 50%; background: var(--areia); }}
.cd-status > span.ok::before {{ background: var(--prazo); }}
.cd-status strong {{ color: var(--tinta); font-weight: 600; }}

/* Faixa "Agora": a decisão do momento, antes de qualquer número */
.cd-agora {{ background: var(--superficie); border: 0; border-left: 4px solid var(--tom);
  border-radius: 0; padding: var(--esp-6) var(--esp-6); margin: var(--esp-2) 0 var(--esp-7);
  display: grid; gap: var(--esp-2); }}
.cd-agora.risco {{ --tom: var(--risco); }} .cd-agora.atencao {{ --tom: var(--atencao); }}
.cd-agora.prazo {{ --tom: var(--prazo); }}
.cd-agora .rotulo {{ font-size: .72rem; font-weight: 700; letter-spacing: .2em; text-transform: uppercase;
  color: var(--tom); }}
.cd-agora .titulo {{ font-family: var(--serif); font-size: var(--agora-titulo); font-weight: 400 !important; line-height: 1.2; font-weight: 500;
  color: var(--tinta); text-wrap: balance; margin: 0; }}
.cd-agora .detalhe {{ font-size: 1rem; line-height: 1.55; color: var(--tinta-2); max-width: 72ch; margin: 0; }}

/* Simulador sem mudança: instrução em vez de cartões repetidos */
.cd-vazio {{ border: 1px dashed var(--areia); border-radius: var(--raio); padding: var(--esp-4) var(--esp-5);
  color: var(--tinta-2); font-size: .95rem; }}

/* Texto da IA / resumo */
.cd-resumo {{ background: transparent; border: 0; border-left: 1px solid var(--tinta); padding: .25rem 0 .25rem 1.5rem;
  font-size: 1.05rem; line-height: 1.7; max-width: 70ch; white-space: pre-wrap; }}
.cd-pergunta {{ font-family: var(--serif); font-size: 1.25rem; margin: 1.5rem 0 .5rem; max-width: 60ch;
  text-wrap: balance; }}
.cd-origem {{ color: var(--tinta-2); font-size: .82rem; margin-top: .5rem; }}
.cd-frase {{ font-family: var(--serif); font-size: 1.45rem; line-height: 1.35; margin: .25rem 0 1rem;
  max-width: 60ch; text-wrap: balance; }}

/* Tabelas */
[data-testid="stDataFrame"] {{ border: 1px solid var(--linha); border-radius: 4px; }}

/* Botões */
.stButton > button, .stDownloadButton > button, [data-testid="stFormSubmitButton"] > button {{ border-radius: 0;
  border-color: var(--tinta); }}
.stDownloadButton > button p, [data-testid="stFormSubmitButton"] > button p {{
  font-size: .75rem; font-weight: 600; letter-spacing: .16em; text-transform: uppercase; }}
.stButton > button p {{ font-weight: 500; }}
.stDownloadButton > button, [data-testid="stFormSubmitButton"] > button {{ background: var(--tinta); color: #fff; }}
.stDownloadButton > button:hover, [data-testid="stFormSubmitButton"] > button:hover {{ background: #3A3733;
  border-color: #3A3733; color: #fff; }}
.stButton > button:hover {{ background: var(--tinta); color: #fff; border-color: var(--tinta); }}
[data-testid="stExpander"] details {{ border-radius: 0; border-color: var(--linha); }}
[data-testid="stDataFrame"] {{ border-radius: 0 !important; }}

/* Chat (Pergunte ao Copiloto): balões como ChatGPT/Claude; pergunta à direita, resposta à esquerda */
.cd-chat-vazio {{ text-align: center; max-width: 560px; margin: 3.5rem auto 1.5rem; }}
.cd-chat-vazio .icone {{ width: 44px; height: 44px; margin: 0 auto 1.25rem; border: 1px solid var(--tinta);
  display: grid; place-items: center; font-family: var(--serif); font-size: 1.3rem; }}
.cd-chat-vazio h2 {{ font-family: var(--serif) !important; font-weight: 400 !important; font-size: 2rem !important;
  line-height: 1.2 !important; margin: 0 0 .5rem !important; padding: 0 !important; }}
.cd-chat-vazio p {{ color: var(--tinta-2); margin: 0; }}
.st-key-cd_sugestoes {{ max-width: 860px; margin: 0 auto 2rem; }}
.st-key-cd_sugestoes button {{ background: var(--superficie); border-color: var(--linha) !important; }}
.st-key-cd_sugestoes button:hover {{ border-color: var(--tinta) !important; background: var(--superficie) !important;
  color: var(--tinta) !important; }}
[data-testid="stChatMessage"] {{ background: transparent; padding: .75rem 0; gap: .9rem; max-width: 820px;
  margin: 0 auto; }}
[data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) {{ flex-direction: row-reverse; justify-content: flex-start; }}
[data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) [data-testid="stChatMessageContent"] {{ background: var(--tinta); color: #fff; padding: .8rem 1.15rem;
  border-radius: 18px 18px 4px 18px; max-width: 75%; width: fit-content; flex: 0 1 auto; height: auto;
  overflow: visible; }}
[data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) [data-testid="stChatMessageContent"] [data-testid="stVerticalBlock"] {{ gap: 0; }}
[data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) [data-testid="stChatMessageContent"] {{ margin-left: auto !important; margin-right: 0 !important; }}
[data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) [data-testid="stMarkdownContainer"] {{ margin-bottom: 0 !important; }}
[data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) [data-testid="stChatMessageContent"] p {{ color: #fff; margin: 0 !important; padding: 0; line-height: 1.5; }}
[data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) [data-testid^="stChatMessageAvatar"] {{ display: none; }}
[data-testid="stChatMessage"]:has([aria-label="Chat message from assistant"]) [data-testid^="stChatMessageAvatar"] {{ background: var(--tinta); border: 0; border-radius: 0; }}
[data-testid="stChatMessage"]:has([aria-label="Chat message from assistant"]) [data-testid^="stChatMessageAvatar"] [data-testid="stIconMaterial"] {{ color: #fff !important; }}
[data-testid="stChatMessage"]:has([aria-label="Chat message from assistant"]) [data-testid="stChatMessageContent"] p {{ font-size: 1.02rem; line-height: 1.7; }}
.cd-chat-fontes {{ font-size: .78rem; color: var(--tinta-2); margin-top: .25rem; }}
[data-testid="stChatInput"] {{ max-width: 820px; margin: 1rem auto 0; }}
[data-testid="stChatInput"] > div {{ border-radius: 24px !important; border: 1px solid var(--tinta) !important;
  background: var(--superficie) !important; }}
[data-testid="stChatInputSubmitButton"] {{ background: var(--tinta) !important; color: #fff !important;
  border-radius: 50% !important; }}

/* Interação: foco visível, ponteiro e transição curta (ui-ux: focus-states, cursor-pointer) */
button, [data-testid="stTab"], summary, label[data-baseweb="checkbox"], [data-baseweb="select"] {{ cursor: pointer; }}
button:focus-visible, [role="tab"]:focus-visible, summary:focus-visible, input:focus-visible,
[data-baseweb="select"]:focus-within {{ outline: var(--foco); outline-offset: 2px; }}
.stButton > button, .stDownloadButton > button {{ min-height: 44px;
  transition: background-color var(--t-rapida) ease-out, border-color var(--t-rapida) ease-out; }}
[data-testid="stExpander"] summary {{ min-height: 44px; }}
@media (prefers-reduced-motion: reduce) {{ *, *::before, *::after {{ transition: none !important;
  animation: none !important; scroll-behavior: auto !important; }} }}

/* Barra lateral */
[data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 {{ font-family: var(--serif); font-weight: 500; }}

/* Celular */
@media (max-width: 640px) {{
  .block-container {{ padding-left: 1rem; padding-right: 1rem; padding-top: 3.5rem; }}
  .cd-cabecalho .cd-titulo {{ font-size: 2rem; }}
  .cd-kpi .valor {{ font-size: 2.2rem; }}
  .cd-frase {{ font-size: 1.2rem; }}
  [role="tablist"] {{ gap: 1.25rem !important; overflow-x: auto; }}
  [data-testid="stHorizontalBlock"] {{ row-gap: .75rem !important; gap: .75rem !important; }}
  .cd-kpis {{ gap: .6rem; }}
  .cd-kpi {{ padding: .85rem 0 .25rem; }}
  .cd-kpi .valor {{ font-size: 1.9rem; margin: .1rem 0; }}
  .cd-agora {{ padding: var(--esp-4) var(--esp-4) var(--esp-4) var(--esp-5); }}
  .cd-agora .titulo {{ font-size: 1.5rem; }}
  .cd-masthead {{ padding-top: 3.5rem; padding-bottom: 1.5rem; }}
  .cd-masthead .cd-titulo {{ font-size: 2.4rem; margin-top: 1.25rem; }}
  .cd-secao {{ margin-top: 2.5rem; }} .cd-secao h2 {{ font-size: 1.6rem !important; }}
  [data-testid="stTab"] p {{ letter-spacing: .12em !important; }}
  .cd-status {{ gap: var(--esp-1) var(--esp-4); }}
}}
</style>
"""


def data_por_extenso(d: date) -> str:
    return f"{DIAS[d.weekday()]}, {d.day} de {MESES[d.month - 1]} de {d.year}"


def cabecalho(d: date, status: list[tuple[str, str, bool]] | None = None) -> str:
    """Faixa preta do topo: sobretítulo e data, nome do app, subtítulo e a linha de estado.
    status = [(rótulo, valor, ok)], ex.: ("IA", "Google Gemini", True)."""
    linha = ""
    if status:
        itens = "".join(f'<span role="listitem" class="{"ok" if ok else ""}">{escape(r)}: '
                        f'<strong>{escape(v)}</strong></span>' for r, v, ok in status)
        linha = f'<div class="cd-status" role="list" aria-label="Estado do sistema">{itens}</div>'
    return ('<header class="cd-masthead"><div class="linha-1">'
            '<span class="cd-sobre">Centro de distribuição · operação do dia</span>'
            f'<span class="cd-sobre">{escape(data_por_extenso(d))}</span></div>'
            '<div class="cd-titulo" role="heading" aria-level="1">Copiloto do CD</div>'
            '<p class="cd-sub">Quem separar primeiro, quantas pessoas faltam e o que contar à liderança.</p>'
            f'{linha}</header>')


def secao(sobre: str, titulo: str) -> str:
    """Título de seção editorial: sobretítulo em caixa alta, título em Bodoni e filete preto acima."""
    return f'<div class="cd-secao"><div class="cd-sobre">{escape(sobre)}</div><h2>{escape(titulo)}</h2></div>'


def faixa_agora(rotulo: str, titulo: str, detalhe: str, tom: str) -> str:
    """A decisão do momento. O tom muda a cor da borda e do rótulo; o rótulo escrito garante que a cor
    nunca é a única pista."""
    return (f'<section class="cd-agora {escape(tom)}" aria-label="{escape(rotulo)}">'
            f'<div class="rotulo">{escape(rotulo)}</div><p class="titulo">{escape(titulo)}</p>'
            f'<p class="detalhe">{escape(detalhe)}</p></section>')


def chat_boas_vindas(titulo: str, texto: str) -> str:
    """Tela inicial do chat, centralizada, como a de um assistente: marca, pergunta e convite."""
    return (f'<div class="cd-chat-vazio"><div class="icone" aria-hidden="true">C</div>'
            f'<h2>{escape(titulo)}</h2><p>{escape(texto)}</p></div>')


def vazio(texto: str) -> str:
    return f'<div class="cd-vazio">{escape(texto)}</div>'


@dataclass
class Kpi:
    rotulo: str
    valor: str
    nota: str = ""
    tom: str = ""  # "", "risco" ou "prazo"
    texto: bool = False  # valor é palavra, não número (fonte um pouco menor)


def kpis(itens: list[Kpi]) -> str:
    cartoes = []
    for k in itens:
        classe = f"cd-kpi {k.tom}".strip()
        valor_cls = "valor texto" if k.texto else "valor"
        nota = f'<div class="nota">{escape(k.nota)}</div>' if k.nota else ""
        cartoes.append(f'<div class="{classe}"><div class="rotulo">{escape(k.rotulo)}</div>'
                       f'<div class="{valor_cls}">{escape(k.valor)}</div>{nota}</div>')
    return f'<div class="cd-kpis">{"".join(cartoes)}</div>'


def bloco_texto(texto: str, origem: str) -> str:
    return f'<div class="cd-resumo">{escape(texto)}</div><div class="cd-origem">{escape(origem)}</div>'


def altura_grafico(linhas: int) -> int:
    return 40 + 52 * linhas


def grafico_risco_por_corte(por_corte: pd.DataFrame) -> alt.Chart:
    """Ordem do dia como um programa de desfile: em cada linha, o horário (serifada) e a transportadora
    acima da barra, que ocupa a largura toda (cabe no celular). Verde = no prazo, vermelho = em risco."""
    base = por_corte.copy()
    base["rotulo"] = base["horario_corte"] + " " + base["transportadora"]
    base["no_prazo"] = base["pedidos_na_fila"] - base["em_risco"]
    longo = base.melt(id_vars=["rotulo", "horario_corte", "transportadora", "valor_em_risco", "pedidos_na_fila"],
                      value_vars=["no_prazo", "em_risco"], var_name="situacao", value_name="pedidos")
    longo["situacao"] = longo["situacao"].map({"no_prazo": "No prazo", "em_risco": "Em risco"})
    longo["ordem"] = longo["situacao"].map({"No prazo": 0, "Em risco": 1})
    ordem_linhas = base.sort_values(["horario_corte", "transportadora"])["rotulo"].tolist()
    y = alt.Y("rotulo:N", sort=ordem_linhas, title=None, axis=None,
              scale=alt.Scale(paddingInner=0, paddingOuter=0))

    barras = alt.Chart(longo).mark_bar(size=12, yOffset=10, stroke=FUNDO, strokeWidth=2).encode(
        y=y,
        x=alt.X("pedidos:Q", stack="zero", title="Pedidos na fila",
                axis=alt.Axis(grid=False, domain=False, ticks=False, tickCount=4, labelColor=TINTA_2,
                              titleColor=TINTA_2, titleFontWeight=500, format=",d")),
        color=alt.Color("situacao:N", scale=alt.Scale(domain=["No prazo", "Em risco"], range=[NO_PRAZO, RISCO]),
                        legend=alt.Legend(title=None, orient="top", direction="horizontal", symbolType="square",
                                          labelColor=TINTA, labelFontSize=13)),
        order=alt.Order("ordem:Q"),
        tooltip=[alt.Tooltip("transportadora:N", title="Transportadora"),
                 alt.Tooltip("horario_corte:N", title="Corte"),
                 alt.Tooltip("situacao:N", title="Situação"),
                 alt.Tooltip("pedidos:Q", title="Pedidos", format=",d"),
                 alt.Tooltip("valor_em_risco:Q", title="Valor em risco (R$)", format=",.2f")],
    )
    linha = alt.Chart(base)
    hora = linha.mark_text(align="left", baseline="alphabetic", dy=-6, font=SEM_SERIFA, fontSize=14,
                           fontWeight=700, color=TINTA).encode(y=y, x=alt.datum(0), text="horario_corte:N")
    nome = linha.mark_text(align="left", baseline="alphabetic", dy=-6, dx=50, font=SEM_SERIFA, fontSize=13,
                           color=TINTA_2).encode(y=y, x=alt.datum(0), text="transportadora:N")
    risco = base[base["em_risco"] > 0]
    rotulos = alt.Chart(risco).mark_text(align="left", dx=6, yOffset=10, font=SEM_SERIFA, fontSize=12,
                                         fontWeight=600, color=TINTA).encode(
        y=y, x=alt.X("pedidos_na_fila:Q"), text=alt.Text("em_risco:Q", format=",d"))
    return (barras + hora + nome + rotulos).properties(
        height=altura_grafico(len(base)), padding={"left": 4, "right": 28, "top": 4, "bottom": 4}).configure(
        font=SEM_SERIFA, background=FUNDO).configure_view(stroke=None).configure_axis(labelFontSize=12)
