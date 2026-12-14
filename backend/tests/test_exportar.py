from datetime import date, datetime
from io import BytesIO

import pandas as pd
from openpyxl import load_workbook

from copiloto_cd import exportar, regras, relatorio

AGORA = datetime(2026, 12, 14, 8, 0)
TRANSP = pd.DataFrame({"transportadora": ["Cedo", "Meio"], "horario_corte": ["10:00", "14:00"]})


def _plano():
    p = pd.DataFrame([{
        "pedido_id": f"p{i:02d}", "marca": "Bruma", "canal": "ecommerce",
        "transportadora": "Cedo" if i < 15 else "Meio", "data_hora_pedido": "2026-12-13",
        "prazo_prometido": pd.Timestamp("2026-12-16"), "status": "aguardando_separacao",
        "qtd_itens": 2, "valor_total": 100.0 + i} for i in range(18)])
    return regras.calcular_plano(p, TRANSP, 2, 3, AGORA)  # capacidade 12 até 10:00 -> 3 em risco


def _abrir(conteudo: bytes):
    return load_workbook(BytesIO(conteudo))


def test_nomes_de_arquivo_com_a_data():
    assert exportar.nome_arquivo_plano(date(2026, 12, 14)) == "plano_do_dia_2026-12-14.xlsx"
    assert exportar.nome_arquivo_relatorio(date(2026, 12, 14), "manha") == "relatorio_do_turno_2026-12-14_manha.xlsx"


def test_plano_tem_as_colunas_e_uma_linha_por_pedido():
    plano = _plano()
    wb = _abrir(exportar.plano_xlsx(plano, "Resumo de teste"))
    assert wb.sheetnames == ["Ordem de separação", "Resumo"]
    ws = wb["Ordem de separação"]
    assert [c.value for c in ws[1]] == exportar.COLUNAS_PLANO
    assert ws.max_row == len(plano.fila) + 1
    primeira = [c.value for c in ws[2]]
    assert primeira[0] == 1 and primeira[1] == plano.fila.loc[0, "pedido_id"]


def test_pedidos_em_risco_destacados_em_vermelho():
    plano = _plano()
    ws = _abrir(exportar.plano_xlsx(plano, "x"))["Ordem de separação"]
    status = {}
    for linha in ws.iter_rows(min_row=2):
        status[linha[1].value] = (linha[9].value, linha[0].fill.fgColor.rgb)
    em_risco = set(plano.em_risco["pedido_id"])
    assert len(em_risco) == 3
    for pid, (texto, cor) in status.items():
        if pid in em_risco:
            assert texto == exportar.EM_RISCO and cor.endswith("F8D7D3")
        else:
            assert texto == exportar.NO_PRAZO and not cor.endswith("F8D7D3")


def test_aba_resumo_tem_totais_por_transportadora_e_texto():
    plano = _plano()
    rs = _abrir(exportar.plano_xlsx(plano, "Texto do resumo do dia"))["Resumo"]
    valores = {r[0].value: r[1].value for r in rs.iter_rows() if r[0].value}
    assert valores["Total pendente (não expedido)"] == plano.indicadores["total_pendentes"]
    assert valores["Total em risco"] == 3
    todas = [c.value for linha in rs.iter_rows() for c in linha]
    assert "Risco por transportadora" in todas
    assert "Cedo" in todas and "Meio" in todas
    assert "Texto do resumo do dia" in todas


def test_plano_vazio_nao_quebra():
    p = pd.DataFrame([{
        "pedido_id": "p1", "marca": "Bruma", "canal": "loja", "transportadora": "Cedo",
        "data_hora_pedido": "2026-12-13", "prazo_prometido": pd.Timestamp("2026-12-16"),
        "status": "expedido", "qtd_itens": 1, "valor_total": 10.0}])
    vazio = regras.calcular_plano(p, TRANSP, 2, 3, AGORA)  # tudo expedido: fila vazia
    ws = _abrir(exportar.plano_xlsx(vazio, "nada"))["Ordem de separação"]
    assert [c.value for c in ws[1]] == exportar.COLUNAS_PLANO and ws.max_row == 1


def test_relatorio_tem_indicadores_por_etapa_e_texto():
    df = pd.DataFrame([
        {"data": "2026-12-14", "turno": "manha", "hora": h, "etapa": e, "volumes": v,
         "meta_por_hora": 100, "pessoas": 5}
        for h, e, v in [(6, "separacao", 90), (6, "conferencia", 100), (6, "expedicao", 120)]])
    rel = relatorio.calcular_relatorio(df, date(2026, 12, 14), "manha")
    ws = _abrir(exportar.relatorio_xlsx(rel, "*Relatório do Turno*\nResultado: ok"))["Relatório do turno"]
    linhas = [[c.value for c in r] for r in ws.iter_rows()]
    cab = next(i for i, l in enumerate(linhas) if l[:len(exportar.COLUNAS_ETAPAS)] == exportar.COLUNAS_ETAPAS)
    etapas = [linhas[cab + k][0] for k in range(1, 4)]
    assert etapas == ["Separação", "Conferência", "Expedição"]
    assert linhas[cab + 1][1] == 90 and linhas[cab + 1][3] == 0.9
    assert "*Relatório do Turno*\nResultado: ok" in [v for l in linhas for v in l]
