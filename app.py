"""Copiloto do CD — interface Streamlit (abas Plano do Dia e Relatório do Turno).

Rodar:  streamlit run app.py
"""

from __future__ import annotations

import json
from html import escape
from datetime import date, datetime, time

import pandas as pd
import streamlit as st

from copiloto_cd import dados, decisao, exportar, ia, llm, perguntas, regras, relatorio, simulador, visual
from copiloto_cd.formato import fmt_sinal, fmt_brl, fmt_brl_curto, fmt_int, fmt_num, fmt_pct
from copiloto_cd.visual import Kpi

st.set_page_config(page_title="Copiloto do CD", layout="wide", initial_sidebar_state="collapsed")
st.html(visual.CSS)


# =====================================================================
# IA (compartilhada pelas abas) — barra lateral
# =====================================================================
def chaves_configuradas() -> dict[str, str]:
    """Chaves vindas do .streamlit/secrets.toml e, por cima, as digitadas nesta sessão."""
    chaves = {}
    try:
        for var in llm.VARIAVEIS_CHAVE:
            if var in st.secrets:
                chaves[var] = str(st.secrets[var])
    except Exception:  # noqa: BLE001 — sem secrets.toml é o caso normal
        pass
    for var in llm.VARIAVEIS_CHAVE:
        if st.session_state.get(f"chave_{var}"):
            chaves[var] = st.session_state[f"chave_{var}"]
    return chaves


@st.cache_resource(ttl=600, show_spinner="Procurando IAs configuradas…")
def opcoes_ia(chaves: tuple[tuple[str, str], ...]):
    return llm.listar_opcoes(dict(chaves))


SEM_IA = "Sem IA (texto padrão)"
with st.sidebar:
    st.header("Inteligência artificial")
    st.caption("Opcional. Sem IA, os textos saem de um modelo pronto e todo o resto funciona igual.")
    with st.expander("Conectar chaves de API", expanded=False):
        st.caption("As chaves ficam só nesta sessão do navegador. Para não digitar de novo, "
                   "salve-as em `.streamlit/secrets.toml` (veja o README).")
        for var, nome in llm.VARIAVEIS_CHAVE.items():
            st.text_input(nome, type="password", key=f"chave_{var}", placeholder=var)
    if st.button("Atualizar lista de IAs", help="Procura de novo as chaves e o Ollama."):
        opcoes_ia.clear()
    OPCOES, AVISOS_IA = opcoes_ia(tuple(sorted(chaves_configuradas().items())))
    por_nome = {o.nome: o for o in OPCOES}
    escolha_ia = st.selectbox("Provedor", [*por_nome, SEM_IA])
    if escolha_ia == SEM_IA:
        PROVEDOR = None
        if not OPCOES:
            st.info("Nenhuma IA conectada. Cole uma chave gratuita do Gemini, Groq ou OpenRouter acima, "
                    "ou rode o Ollama no computador.")
    else:
        opcao = por_nome[escolha_ia]
        modelo = st.selectbox("Modelo", opcao.modelos, index=opcao.modelos.index(opcao.padrao),
                              help="O padrão é o recomendado para este provedor.")
        PROVEDOR = opcao.provedor(modelo)
    for aviso in AVISOS_IA:
        st.warning(aviso)


@st.cache_data(show_spinner="Escrevendo o texto…")
def texto_cache(tipo: str, chave: str, _ind: dict, _tabela, _provedor):
    if tipo == "plano":
        return ia.gerar_resumo(_ind, _tabela, _provedor)
    return ia.gerar_relatorio(_ind, _tabela, _provedor)


def chave_de(ind: dict, tabela) -> str:
    # Trocar provedor ou modelo muda a chave e gera o texto de novo (a chave de API não entra aqui).
    ia_usada = f"{PROVEDOR.nome}|{PROVEDOR.modelo}" if PROVEDOR else "template"
    return json.dumps({k: str(v) for k, v in ind.items()}, sort_keys=True) + tabela.to_json() + ia_usada


def legenda_origem(origem: str) -> str:
    return (f"Escrito pela IA ({origem}) a partir dos números calculados." if origem != "template"
            else "Texto padrão, montado a partir dos números calculados.")


def botao_copiar(texto: str, rotulo: str = "Copiar relatório") -> None:
    """Botão que copia o texto para a área de transferência (com plano B para navegadores antigos)."""
    # O texto pode vir da IA: escapar "<" impede que um "</script>" feche o script e injete HTML.
    alvo = json.dumps(texto).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    st.iframe(f"""
<style>
  body {{ margin: 0; font: 600 14px/1 "Hanken Grotesk", system-ui, sans-serif; }}
  button {{ font: inherit; padding: .6rem 1.1rem; border-radius: 4px; border: 1px solid {visual.TINTA};
    background: {visual.FUNDO}; color: {visual.TINTA}; cursor: pointer; transition: background .15s ease-out; }}
  button:hover {{ background: {visual.AREIA_CLARA}; }}
  button:focus-visible {{ outline: 2px solid {visual.DESTAQUE}; outline-offset: 2px; }}
  body {{ display: flex; align-items: center; height: 46px; }}
</style>
<button id="b" aria-live="polite">{rotulo}</button>
<script>
const texto = {alvo};
document.getElementById("b").onclick = async () => {{
  try {{ await navigator.clipboard.writeText(texto); }}
  catch (e) {{
    const t = document.createElement("textarea"); t.value = texto; document.body.appendChild(t);
    t.select(); document.execCommand("copy"); t.remove();
  }}
  const b = document.getElementById("b"); b.textContent = "Copiado";
  setTimeout(() => {{ b.textContent = {json.dumps(rotulo)}; }}, 2000);
}};
</script>""", height=48, width=150)


XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def baixar_xlsx(rotulo: str, gerar, nome: str, chave: str, versao: str) -> None:
    """Botão de download do Excel; se a geração falhar, mostra aviso em vez de quebrar a tela.

    O arquivo só é gerado de novo quando `versao` muda (mexer no simulador não refaz o Excel).
    """
    cache = st.session_state.setdefault("_xlsx", {})
    try:
        if cache.get(chave, (None,))[0] != versao:
            cache[chave] = (versao, gerar())
        conteudo = cache[chave][1]
    except Exception as e:  # noqa: BLE001 — qualquer falha vira aviso, a tela continua
        st.warning(f"Não foi possível gerar o Excel: {e}")
        return
    st.download_button(rotulo, conteudo, file_name=nome, mime=XLSX_MIME, key=chave)


STATUS_LEGIVEL = {"aguardando_separacao": "Aguardando separação", "em_separacao": "Em separação",
                  "separado": "Separado", "conferido": "Conferido", "expedido": "Expedido"}
CANAL_LEGIVEL = {"ecommerce": "E-commerce", "loja": "Loja", "atacado": "Atacado"}


def tabela_br(df: pd.DataFrame, dinheiro=(), inteiros=(), pct=(), decimais=(), situacao: str | None = None):
    """Formata a tabela em pt-BR (R$ 1.234,56) sem mudar os valores, que continuam ordenáveis."""
    formatos = {c: fmt_brl for c in dinheiro}
    formatos |= {c: fmt_int for c in inteiros}
    formatos |= {c: fmt_pct for c in pct}
    formatos |= {c: fmt_num for c in decimais}
    estilo = df.style.format({c: f for c, f in formatos.items() if c in df})  # uma chamada só
    if situacao and situacao in df:
        estilo = estilo.map(colorir_situacao, subset=[situacao])
    return estilo


def colorir_situacao(valor: str) -> str:
    if valor == exportar.EM_RISCO:
        return f"color: {visual.RISCO}; font-weight: 600"
    if valor == exportar.NO_PRAZO:
        return f"color: {visual.NO_PRAZO_TEXTO}"
    return ""


# Links diretos: ?aba=relatorio abre o Relatório do Turno; ?hora=08:00 fixa a hora de referência do plano.
CONTEXTO = perguntas.Contexto()  # preenchido pelas abas Plano e Relatório, nesta ordem

def hora_padrao() -> time:
    try:
        return datetime.strptime(st.query_params.get("hora", ""), "%H:%M").time()
    except ValueError:
        agora = datetime.now().time().replace(second=0, microsecond=0)
        # fora do horário de turno, usa 08:00 para a simulação fazer sentido
        return agora if time(6, 0) <= agora <= time(17, 0) else time(8, 0)


def estado_do_sistema() -> list[tuple[str, str, bool]]:
    """Hora de referência, origem dos dados e IA ativa: visíveis sem abrir a barra lateral."""
    s = st.session_state
    hora = s.get("plano_hora") or hora_padrao()
    ia_txt = PROVEDOR.nome if PROVEDOR else "desligada (texto padrão)"
    return [("Situação às", f"{hora:%H:%M}", True),
            ("Dados", "de exemplo" if s.get("plano_exemplo", True) else "arquivos enviados", True),
            ("IA", ia_txt, PROVEDOR is not None)]


st.html(visual.cabecalho(date.today(), estado_do_sistema()))

ABAS = {"plano": "Plano do Dia", "relatorio": "Relatório do Turno", "pergunte": "Pergunte ao Copiloto"}
aba_plano, aba_relatorio, aba_pergunte = st.tabs(list(ABAS.values()),
                                   default=ABAS.get(st.query_params.get("aba", "plano"), ABAS["plano"]))


# =====================================================================
# Plano do Dia
# =====================================================================
@st.cache_data
def exemplo_pedidos(hoje: date):
    return dados.gerar_pedidos(hoje), dados.gerar_transportadoras()


def tela_simulador(pedidos, transportadoras, pessoas: int, ritmo: float, agora: datetime) -> None:
    st.html(visual.secao("Cenários", "Simulador “E se”"))
    s1, s2 = st.columns(2, gap="large")
    ajuste = s1.slider("Ajuste de pessoas na separação", simulador.AJUSTE_MIN, simulador.AJUSTE_MAX, 0,
                       format="%+d", help=f"Em relação às {pessoas} pessoas informadas.")
    ritmo_max = max(40.0, ritmo * 2)
    opcoes_ritmo = sorted({i / 2 for i in range(int(ritmo_max * 2) + 1)} | {float(ritmo)})
    ritmo_sim = s2.select_slider("Ritmo médio simulado (pedidos/pessoa/hora)", opcoes_ritmo, float(ritmo),
                                 format_func=fmt_num)
    try:
        comp = simulador.comparar(pedidos, transportadoras, pessoas, ritmo, agora, ajuste, ritmo_sim)
    except ValueError as e:
        st.warning(f"Não foi possível simular: {e}")
        return
    if comp.pessoas_depois == comp.pessoas_antes and comp.ritmo_depois == comp.ritmo_antes:
        st.html(visual.vazio(f"Hoje: {fmt_int(comp.risco_antes)} pedidos em risco com {fmt_int(pessoas)} pessoas a "
                             f"{fmt_num(ritmo)} pedidos/h. Mova os controles acima para ver outro cenário."))
        return
    st.html(f'<p class="cd-frase">{escape(comp.frase)}</p>')
    # Vermelho só para quantidade em risco; melhora aparece por sinal e palavra, nunca em verde.
    st.html(visual.kpis([
        Kpi("Em risco hoje", fmt_int(comp.risco_antes), f"com {fmt_int(pessoas)} pessoas a {fmt_num(ritmo)}/h",
            "risco" if comp.risco_antes else ""),
        Kpi("Em risco no cenário", fmt_int(comp.risco_depois),
            f"com {fmt_int(comp.pessoas_depois)} pessoas a {fmt_num(comp.ritmo_depois)}/h"
            + (f" · {fmt_sinal(comp.dif_pedidos)} pedidos" if comp.dif_pedidos else ""), "risco" if comp.risco_depois else ""),
        Kpi("Valor protegido" if comp.dif_valor < 0 else "Valor a mais em risco" if comp.dif_valor > 0
            else "Diferença em valor", fmt_brl_curto(comp.dif_valor), fmt_brl(abs(comp.dif_valor))),
    ]))
    tabela = comp.por_corte.rename(columns={
        "horario_corte": "Corte", "transportadora": "Transportadora", "pedidos_na_fila": "Na fila",
        "em_risco_antes": "Em risco hoje", "em_risco_depois": "Em risco no cenário", "dif_em_risco": "Diferença",
        "valor_em_risco_antes": "Valor em risco hoje", "valor_em_risco_depois": "Valor em risco no cenário",
        "dif_valor": "Diferença em valor"})
    with st.expander("Ver cenário por corte"):
        st.dataframe(tabela_br(tabela, dinheiro=("Valor em risco hoje", "Valor em risco no cenário",
                                                 "Diferença em valor"),
                               inteiros=("Na fila", "Em risco hoje", "Em risco no cenário", "Diferença")),
                     hide_index=True, width="stretch")


def resumo_entradas() -> str:
    s = st.session_state
    if "plano_pessoas" not in s:
        return "Dados e equipe do turno"
    origem = "dados de exemplo" if s.get("plano_exemplo", True) else "arquivos enviados"
    return (f"Dados e equipe do turno: {fmt_int(s['plano_pessoas'])} pessoas · "
            f"{fmt_num(s['plano_ritmo'])} pedidos/pessoa/hora · a partir das {s['plano_hora']:%H:%M} · {origem}")


def tela_plano() -> None:
    with st.expander(resumo_entradas(), expanded=False):
        c1, c2, c3, c4 = st.columns(4)
        usar_exemplo = c1.toggle("Usar dados de exemplo", value=True, key="plano_exemplo")
        pessoas = c2.number_input("Pessoas na separação", min_value=0, max_value=500, value=8, step=1,
                                  key="plano_pessoas")
        ritmo = c3.number_input("Ritmo médio (pedidos/pessoa/hora)", min_value=0.0, max_value=500.0, value=15.0,
                                step=0.5, key="plano_ritmo")
        hora = c4.time_input("Calcular a partir de", value=hora_padrao(), step=900, key="plano_hora")
        arq_pedidos = arq_transp = None
        if not usar_exemplo:
            u1, u2 = st.columns(2)
            arq_pedidos = u1.file_uploader("pedidos.csv", type="csv")
            arq_transp = u2.file_uploader("transportadoras.csv", type="csv")
    agora = datetime.combine(date.today(), hora)

    try:
        if usar_exemplo:
            pedidos, transportadoras = exemplo_pedidos(date.today())
        else:
            if not (arq_pedidos and arq_transp):
                st.info("Envie pedidos.csv e transportadoras.csv acima, ou ligue “Usar dados de exemplo”.")
                return
            pedidos = dados.ler_pedidos(arq_pedidos)
            transportadoras = dados.ler_transportadoras(arq_transp)
        plano = regras.calcular_plano(pedidos, transportadoras, int(pessoas), float(ritmo), agora)
        CONTEXTO.plano = plano  # alimenta a aba Pergunte ao Copiloto (só agregados saem de lá)
    except (ValueError, KeyError, pd.errors.ParserError, UnicodeDecodeError) as e:
        st.error(f"Não foi possível montar o plano: {e}. Confira o arquivo e tente de novo.")
        return

    ind = plano.indicadores
    em_risco = ind["pedidos_em_risco"]
    d = decisao.decisao_plano(ind, plano.por_corte)
    st.html(visual.faixa_agora(d.rotulo, d.titulo, d.detalhe, d.tom))
    na_fila = ind["pendentes_na_fila_separacao"]
    st.html(visual.kpis([
        Kpi("Pedidos pendentes", fmt_int(ind["total_pendentes"]),
            f"{fmt_int(ind['pendentes_na_fila_separacao'])} na fila de separação"),
        Kpi("Em risco de perder o corte", fmt_int(em_risco),
            (f"{fmt_pct(100 * em_risco / na_fila)} da fila de separação" if em_risco and na_fila
             else "todos no prazo"), "risco" if em_risco else "prazo"),
        Kpi("Valor em risco", fmt_brl_curto(ind["valor_em_risco"]) if em_risco else "R$ 0",
            fmt_brl(ind["valor_em_risco"]), "risco" if em_risco else "prazo"),
    ]))
    st.caption(f"Capacidade: {fmt_int(pessoas)} pessoas × {fmt_num(ritmo)} pedidos/h = "
               f"{fmt_num(ind['capacidade_por_hora'])} pedidos por hora.")

    st.html(visual.secao("Leitura da IA", "Resumo do dia"))
    texto, origem, aviso = texto_cache("plano", chave_de(ind, plano.por_corte), ind, plano.por_corte, PROVEDOR)
    if aviso:
        st.warning(aviso)
    st.html(visual.bloco_texto(texto, legenda_origem(origem)))

    st.html(visual.secao("Cortes de hoje", "Risco por corte"))
    if plano.por_corte.empty:
        st.info("Nenhum pedido na fila de separação.")
    else:
        st.altair_chart(visual.grafico_risco_por_corte(plano.por_corte), width="stretch", theme=None,
                        height=visual.altura_grafico(len(plano.por_corte)))
        with st.expander("Ver em tabela"):
            t = plano.por_corte.rename(columns={
                "horario_corte": "Corte", "transportadora": "Transportadora", "pedidos_na_fila": "Na fila",
                "em_risco": "Em risco", "valor_em_risco": "Valor em risco",
                "capacidade_ate_corte": "Capacidade até o corte", "corte_encerrado": "Corte encerrado"})
            t["Corte encerrado"] = t["Corte encerrado"].map({True: "Sim", False: "Não"})
            st.dataframe(tabela_br(t, dinheiro=("Valor em risco",),
                                   inteiros=("Na fila", "Em risco", "Capacidade até o corte")),
                         hide_index=True, width="stretch")

    tela_simulador(pedidos, transportadoras, int(pessoas), float(ritmo), agora)

    st.html(visual.secao("Prioridade", "Ordem de separação"))
    st.caption("Prazo para hoje ou vencido primeiro, depois corte mais cedo, prazo mais próximo e maior valor. "
               "Pedidos de cortes já encerrados ficam no fim.")
    tabela = plano.fila.assign(
        situacao=plano.fila["em_risco"].map({True: exportar.EM_RISCO, False: exportar.NO_PRAZO}),
        status=plano.fila["status"].map(STATUS_LEGIVEL).fillna(plano.fila["status"]),
        canal=plano.fila["canal"].map(CANAL_LEGIVEL).fillna(plano.fila["canal"]))
    colunas = {"posicao": "Ordem", "pedido_id": "Pedido", "marca": "Marca", "canal": "Canal",
               "transportadora": "Transportadora", "horario_corte": "Corte", "prazo_prometido": "Prazo",
               "qtd_itens": "Itens", "valor_total": "Valor", "status": "Status", "situacao": "Situação"}
    config = {"Prazo": st.column_config.DateColumn(format="DD/MM/YYYY")}
    so_risco = st.toggle(f"Mostrar só os pedidos em risco ({fmt_int(em_risco)})", value=False)
    visao = tabela[tabela["em_risco"]] if so_risco else tabela
    visao = visao[list(colunas)].rename(columns=colunas)
    st.dataframe(tabela_br(visao, dinheiro=("Valor",), situacao="Situação"), hide_index=True, width="stretch",
                 column_config=config, height=420)
    baixar_xlsx("Baixar plano do dia (Excel)", lambda: exportar.plano_xlsx(plano, texto),
                exportar.nome_arquivo_plano(agora.date()), "xlsx_plano",
                chave_de(ind, plano.por_corte) + texto)


# =====================================================================
# Relatório do Turno
# =====================================================================
@st.cache_data
def exemplo_produtividade(hoje: date):
    return dados.normalizar_produtividade(dados.gerar_produtividade(hoje))


def tela_relatorio() -> None:
    c1, c2 = st.columns([1, 2], gap="large")
    usar_exemplo = c1.toggle("Usar dados de exemplo", value=True, key="rel_exemplo")
    try:
        if usar_exemplo:
            prod = exemplo_produtividade(date.today())
        else:
            arq = c2.file_uploader("produtividade.csv", type="csv")
            if not arq:
                st.info("Envie produtividade.csv, ou ligue “Usar dados de exemplo”.")
                return
            prod = dados.ler_produtividade(arq)
        opcoes = relatorio.turnos_disponiveis(prod)
        escolha = c2.selectbox(
            "Turno", opcoes, format_func=lambda p: f"{relatorio.nome_turno(p[1])} – {p[0]:%d/%m/%Y}")
        rel = relatorio.calcular_relatorio(prod, *escolha)
        CONTEXTO.relatorio = rel
    except (ValueError, KeyError, TypeError, pd.errors.ParserError, UnicodeDecodeError) as e:
        st.error(f"Não foi possível montar o relatório: {e}. Confira o arquivo e tente de novo.")
        return

    ind = rel.indicadores
    d = decisao.decisao_relatorio(ind)
    st.html(visual.faixa_agora(d.rotulo, d.titulo, d.detalhe, d.tom))
    st.html(visual.kpis([
        Kpi("Volumes no turno", fmt_int(ind["total_volumes"]), f"meta {fmt_int(ind['meta_total'])}"),
        Kpi("Meta atingida", fmt_pct(ind["pct_geral"]), f"{ind['turno_nome']}, {ind['hora_inicio']}–{ind['hora_fim']}"),
        Kpi("Etapa mais lenta", ind["etapa_mais_lenta_nome"],
            f"{fmt_pct(ind['pct_etapa_mais_lenta'])} da meta", texto=True),
        Kpi("Pior hora", ind["pior_hora"], f"{fmt_pct(ind['pct_pior_hora'])} da meta, puxada pela "
            f"{ind['etapa_pior_hora_nome'].lower()}"),
    ]))

    st.html(visual.secao("Para enviar", "Relatório para a liderança"))
    texto, origem, aviso = texto_cache("relatorio", chave_de(ind, rel.por_etapa), ind, rel.por_etapa, PROVEDOR)
    if aviso:
        st.warning(aviso)
    st.html(visual.bloco_texto(texto, legenda_origem(origem) + " Os asteriscos viram negrito no WhatsApp."))
    with st.container(horizontal=True, gap="small", vertical_alignment="center"):
        botao_copiar(texto)
        baixar_xlsx("Baixar relatório (Excel)", lambda: exportar.relatorio_xlsx(rel, texto),
                    exportar.nome_arquivo_relatorio(ind["data"], ind["turno"]), "xlsx_relatorio",
                    chave_de(ind, rel.por_etapa) + texto)

    e1, e2 = st.columns(2, gap="large")
    with e1:
        st.html(visual.secao("Etapas", "Por etapa"))
        st.dataframe(tabela_br(
            rel.por_etapa[["etapa_nome", "volumes", "meta", "pct_meta", "deficit", "pessoas_media"]].rename(columns={
                "etapa_nome": "Etapa", "volumes": "Volumes", "meta": "Meta", "pct_meta": "% da meta",
                "deficit": "Abaixo da meta", "pessoas_media": "Pessoas (média)"}),
            inteiros=("Volumes", "Meta", "Abaixo da meta"), pct=("% da meta",), decimais=("Pessoas (média)",)),
            hide_index=True, width="stretch")
    with e2:
        st.html(visual.secao("Ritmo", "Hora a hora"))
        st.dataframe(
            rel.por_hora[["hora_fmt", "volumes", "meta", "pct_meta"]].rename(columns={
                "hora_fmt": "Hora", "volumes": "Volumes", "meta": "Meta", "pct_meta": "% da meta"}),
            hide_index=True, width="stretch",
            column_config={"% da meta": st.column_config.ProgressColumn(format="%.0f%%", min_value=0, max_value=120)})


# =====================================================================
# Pergunte ao Copiloto
# =====================================================================
NOME_FERRAMENTA = {
    "resumo_geral": "Resumo geral", "risco_por_marca": "Risco por marca",
    "risco_por_transportadora": "Risco por transportadora", "risco_por_canal": "Risco por canal",
    "produtividade_turno": "Produtividade do turno",
}


def fontes_disponiveis() -> str:
    partes = []
    if CONTEXTO.plano is not None:
        partes.append(f"Plano do Dia ({CONTEXTO.plano.indicadores['hora_referencia']})")
    if CONTEXTO.relatorio is not None:
        i = CONTEXTO.relatorio.indicadores
        partes.append(f"Relatório do Turno ({i['turno_nome']}, {i['data_fmt']})")
    return " e ".join(partes) if partes else "nenhum dado carregado"


def _markdown_seguro(texto: str) -> str:
    # "R$ 10 ... R$ 20" viraria fórmula matemática no Markdown do Streamlit: escapar o cifrão.
    return texto.replace("$", "\\$")


def _resposta_no_balao(item: dict) -> None:
    st.markdown(_markdown_seguro(item["texto"]))
    usadas = ", ".join(dict.fromkeys(NOME_FERRAMENTA.get(n, n) for n in item["usadas"]))
    fontes = f"Consultou: {usadas}" if usadas else "Sem consulta aos dados"
    st.html(f'<div class="cd-chat-fontes">{escape(fontes)} · {escape(item["ia"])}</div>')
    if item.get("aviso"):
        st.caption(f"Aviso: {item['aviso']}.")


def tela_pergunte() -> None:
    conversa = st.session_state.setdefault("conversa", [])  # do mais antigo para o mais novo, como num chat
    topo1, topo2 = st.columns([4, 1], vertical_alignment="center")
    topo1.caption(f"A IA consulta só totais calculados pelo app (por marca, transportadora, canal e etapa), "
                  f"nunca pedidos ou clientes. Dados: {fontes_disponiveis()}.")
    if conversa and topo2.button("Nova conversa", icon=":material/add:", width="stretch"):
        st.session_state["conversa"] = []
        st.rerun()

    if PROVEDOR is None:
        st.html(visual.chat_boas_vindas("Conecte uma IA para conversar",
                                        "Abra a barra lateral (seta no canto superior esquerdo) e cole uma chave "
                                        "gratuita em “Conectar chaves de API”. O Plano do Dia e o Relatório do Turno "
                                        "funcionam sem IA."))
        return

    mensagens = st.container()
    pendente = st.session_state.pop("pergunta_sugerida", None)
    if not conversa and not pendente:
        with mensagens:
            st.html(visual.chat_boas_vindas("Como posso ajudar na operação de hoje?",
                                            "Pergunte sobre pedidos em risco, transportadoras, marcas, canais "
                                            "ou o desempenho do turno."))
            with st.container(horizontal=True, gap="small", horizontal_alignment="center", key="cd_sugestoes"):
                for i, exemplo in enumerate(perguntas.PERGUNTAS_EXEMPLO):
                    if st.button(exemplo, key=f"exemplo_{i}"):
                        st.session_state["pergunta_sugerida"] = exemplo
                        st.rerun()

    digitada = st.chat_input("Pergunte sobre os dados do dia…", key="cd_chat_input")
    pergunta = (digitada or pendente or "").strip()

    with mensagens:
        for item in conversa:
            with st.chat_message("user", avatar=":material/person:"):
                st.markdown(_markdown_seguro(item["pergunta"]))
            with st.chat_message("assistant", avatar=":material/inventory_2:"):
                _resposta_no_balao(item)
        if pergunta:
            with st.chat_message("user", avatar=":material/person:"):
                st.markdown(_markdown_seguro(pergunta))
            with st.chat_message("assistant", avatar=":material/inventory_2:"):
                with st.spinner("Consultando os números…"):
                    try:
                        chamar = llm.chamada_http_ferramentas(PROVEDOR)
                        r = perguntas.responder(pergunta, CONTEXTO, chamar)
                        item = {"pergunta": pergunta, "texto": r.texto, "usadas": r.ferramentas_usadas,
                                "aviso": r.aviso, "ia": f"{PROVEDOR.nome} · {chamar.modelo_usado}"}
                    except llm.ErroIA as e:
                        item = None
                        st.warning(f"A IA não respondeu ({e}). Tente de novo ou troque o modelo na barra lateral.")
                if item:
                    conversa.append(item)
                    st.rerun()  # redesenha a conversa já com a resposta e mostra "Nova conversa"


with aba_plano:
    tela_plano()
with aba_relatorio:
    tela_relatorio()
with aba_pergunte:
    tela_pergunte()
