"""Exportação em Excel (.xlsx) do Plano do Dia e do Relatório do Turno, com openpyxl.

Só formata o que já foi calculado em `regras` e `relatorio`; não calcula nada novo.
"""

from __future__ import annotations

from datetime import date
from io import BytesIO

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from .regras import PlanoDoDia
from .relatorio import RelatorioTurno

COLUNAS_PLANO = [
    "Posição na fila", "pedido_id", "marca", "canal", "transportadora", "Horário de corte",
    "prazo_prometido", "qtd_itens", "valor_total", "Status de risco",
]
COLUNAS_ETAPAS = ["Etapa", "Volumes", "Meta", "% da meta", "Abaixo da meta", "Pessoas (média)"]

EM_RISCO, NO_PRAZO = "Em risco", "No prazo"
_VERMELHO = PatternFill("solid", fgColor="F8D7D3")
_FONTE_VERMELHA = Font(color="9B1C1C", bold=True)
_CABECALHO = PatternFill("solid", fgColor="1F1F1F")
_FONTE_CABECALHO = Font(color="FFFFFF", bold=True)
_TITULO = Font(bold=True, size=14)
_NEGRITO = Font(bold=True)
_BRL = 'R$ #,##0.00'


def nome_arquivo_plano(dia: date) -> str:
    return f"plano_do_dia_{dia.isoformat()}.xlsx"


def nome_arquivo_relatorio(dia: date, turno: str) -> str:
    return f"relatorio_do_turno_{dia.isoformat()}_{turno}.xlsx"


def _cabecalho(ws: Worksheet, linha: int, nomes: list[str]) -> None:
    for col, nome in enumerate(nomes, start=1):
        c = ws.cell(row=linha, column=col, value=nome)
        c.fill, c.font = _CABECALHO, _FONTE_CABECALHO
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _larguras(ws: Worksheet, larguras: dict[int, int]) -> None:
    for col, w in larguras.items():
        ws.column_dimensions[get_column_letter(col)].width = w


def _texto_longo(ws: Worksheet, linha: int, titulo: str, texto: str, colunas: int = 6) -> None:
    ws.cell(row=linha, column=1, value=titulo).font = _NEGRITO
    ws.merge_cells(start_row=linha + 1, start_column=1, end_row=linha + 1, end_column=colunas)
    c = ws.cell(row=linha + 1, column=1, value=texto)
    c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.row_dimensions[linha + 1].height = max(60, 15 * (texto.count("\n") + len(texto) // 90 + 1))


def _bytes(wb: Workbook) -> bytes:
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def plano_xlsx(plano: PlanoDoDia, resumo_texto: str) -> bytes:
    wb = Workbook()

    # ---- Aba 1: ordem de separação ----
    ws = wb.active
    ws.title = "Ordem de separação"
    _cabecalho(ws, 1, COLUNAS_PLANO)
    for i, r in enumerate(plano.fila.itertuples(index=False), start=2):
        valores = [
            int(r.posicao), r.pedido_id, r.marca, r.canal, r.transportadora, r.horario_corte,
            pd.Timestamp(r.prazo_prometido).date(), int(r.qtd_itens), float(r.valor_total),
            EM_RISCO if r.em_risco else NO_PRAZO,
        ]
        for col, v in enumerate(valores, start=1):
            c = ws.cell(row=i, column=col, value=v)
            if r.em_risco:
                c.fill = _VERMELHO
        ws.cell(row=i, column=7).number_format = "DD/MM/YYYY"
        ws.cell(row=i, column=9).number_format = _BRL
        if r.em_risco:
            ws.cell(row=i, column=10).font = _FONTE_VERMELHA
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(COLUNAS_PLANO))}{max(1, len(plano.fila) + 1)}"
    _larguras(ws, {1: 10, 2: 14, 3: 16, 4: 12, 5: 20, 6: 12, 7: 14, 8: 10, 9: 14, 10: 14})

    # ---- Aba 2: resumo ----
    rs = wb.create_sheet("Resumo")
    ind = plano.indicadores
    rs.cell(row=1, column=1, value=f"Plano do Dia – {ind['data_referencia']} às {ind['hora_referencia']}").font = _TITULO
    linhas = [
        ("Total pendente (não expedido)", ind["total_pendentes"], None),
        ("Na fila de separação", ind["pendentes_na_fila_separacao"], None),
        ("Total em risco", ind["pedidos_em_risco"], None),
        ("Valor em risco", ind["valor_em_risco"], _BRL),
        ("Pessoas na separação", ind["pessoas_separacao"], None),
        ("Ritmo (pedidos/pessoa/hora)", ind["ritmo_pedidos_pessoa_hora"], None),
    ]
    for i, (rotulo, valor, fmt) in enumerate(linhas, start=3):
        rs.cell(row=i, column=1, value=rotulo).font = _NEGRITO
        c = rs.cell(row=i, column=2, value=valor)
        if fmt:
            c.number_format = fmt

    inicio = 3 + len(linhas) + 1
    rs.cell(row=inicio, column=1, value="Risco por transportadora").font = _NEGRITO
    _cabecalho(rs, inicio + 1, ["Horário de corte", "Transportadora", "Na fila", "Em risco", "Valor em risco"])
    for i, r in enumerate(plano.por_corte.itertuples(index=False), start=inicio + 2):
        for col, v in enumerate([r.horario_corte, r.transportadora, int(r.pedidos_na_fila), int(r.em_risco),
                                 float(r.valor_em_risco)], start=1):
            c = rs.cell(row=i, column=col, value=v)
            if r.em_risco:
                c.fill = _VERMELHO
        rs.cell(row=i, column=5).number_format = _BRL

    _texto_longo(rs, inicio + 3 + len(plano.por_corte), "Resumo do dia", resumo_texto, colunas=5)
    _larguras(rs, {1: 32, 2: 22, 3: 12, 4: 12, 5: 18})
    return _bytes(wb)


def relatorio_xlsx(rel: RelatorioTurno, texto: str) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Relatório do turno"
    ind = rel.indicadores
    ws.cell(row=1, column=1,
            value=f"Relatório do Turno – {ind['turno_nome']} {ind['data_fmt']} "
                  f"({ind['hora_inicio']}–{ind['hora_fim']})").font = _TITULO

    gerais = [
        ("Volumes no turno (soma das etapas)", ind["total_volumes"], None),
        ("Meta do turno", ind["meta_total"], None),
        ("% da meta (geral)", ind["pct_geral"] / 100, "0.0%"),
        ("Etapa mais lenta", ind["etapa_mais_lenta_nome"], None),
        ("Pior hora", ind["pior_hora"], None),
        ("% da meta na pior hora", ind["pct_pior_hora"] / 100, "0.0%"),
    ]
    for i, (rotulo, valor, fmt) in enumerate(gerais, start=3):
        ws.cell(row=i, column=1, value=rotulo).font = _NEGRITO
        c = ws.cell(row=i, column=2, value=valor)
        if fmt:
            c.number_format = fmt

    inicio = 3 + len(gerais) + 1
    ws.cell(row=inicio, column=1, value="Indicadores por etapa").font = _NEGRITO
    _cabecalho(ws, inicio + 1, COLUNAS_ETAPAS)
    for i, r in enumerate(rel.por_etapa.itertuples(index=False), start=inicio + 2):
        valores = [r.etapa_nome, int(r.volumes), int(r.meta), float(r.pct_meta) / 100, int(r.deficit),
                   float(r.pessoas_media)]
        for col, v in enumerate(valores, start=1):
            c = ws.cell(row=i, column=col, value=v)
            if r.pct_meta < 100:
                c.fill = _VERMELHO
        ws.cell(row=i, column=4).number_format = "0.0%"

    _texto_longo(ws, inicio + 3 + len(rel.por_etapa), "Texto do relatório", texto)
    _larguras(ws, {1: 36, 2: 14, 3: 12, 4: 12, 5: 16, 6: 16})
    return _bytes(wb)
