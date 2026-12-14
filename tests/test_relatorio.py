from datetime import date

import pandas as pd
import pytest

from copiloto_cd import dados, relatorio

DIA = date(2026, 12, 12)


def linha(hora, etapa, volumes, meta, pessoas=5, turno="manha", data="2026-12-12"):
    return {"data": data, "turno": turno, "hora": hora, "etapa": etapa,
            "volumes": volumes, "meta_por_hora": meta, "pessoas": pessoas}


def turno_exemplo():
    """Manhã com 2 horas. Separação é a mais lenta; 07:00 é a pior hora."""
    return pd.DataFrame([
        linha(6, "separacao", 90, 100), linha(6, "conferencia", 100, 100), linha(6, "expedicao", 110, 100),
        linha(7, "separacao", 50, 100), linha(7, "conferencia", 95, 100), linha(7, "expedicao", 100, 100),
        # outro turno e outro dia não podem contaminar o cálculo
        linha(14, "separacao", 1, 100, turno="tarde"),
        linha(6, "separacao", 1, 100, data="2026-12-11"),
    ])


def test_volumes_por_etapa_e_total():
    rel = relatorio.calcular_relatorio(turno_exemplo(), DIA, "manha")
    vol = dict(zip(rel.por_etapa["etapa"], rel.por_etapa["volumes"]))
    assert vol == {"separacao": 140, "conferencia": 195, "expedicao": 210}
    assert rel.indicadores["total_volumes"] == 545
    assert rel.indicadores["meta_total"] == 600


def test_percentual_da_meta_por_etapa():
    rel = relatorio.calcular_relatorio(turno_exemplo(), DIA, "manha")
    pct = dict(zip(rel.por_etapa["etapa"], rel.por_etapa["pct_meta"]))
    assert pct["separacao"] == pytest.approx(70.0)
    assert pct["conferencia"] == pytest.approx(97.5)
    assert pct["expedicao"] == pytest.approx(105.0)
    assert rel.indicadores["pct_geral"] == pytest.approx(545 / 600 * 100)


def test_etapas_em_ordem_do_fluxo():
    rel = relatorio.calcular_relatorio(turno_exemplo(), DIA, "manha")
    assert list(rel.por_etapa["etapa"]) == ["separacao", "conferencia", "expedicao"]


def test_etapa_mais_lenta_e_deficit():
    ind = relatorio.calcular_relatorio(turno_exemplo(), DIA, "manha").indicadores
    assert ind["etapa_mais_lenta"] == "separacao"
    assert ind["pct_etapa_mais_lenta"] == pytest.approx(70.0)
    assert ind["deficit_etapa_mais_lenta"] == 60


def test_pior_hora_e_etapa_responsavel():
    ind = relatorio.calcular_relatorio(turno_exemplo(), DIA, "manha").indicadores
    # 06:00 = 300/300 = 100%; 07:00 = 245/300 = 81,7%
    assert ind["pior_hora"] == "07:00"
    assert ind["pct_pior_hora"] == pytest.approx(245 / 300 * 100)
    assert ind["etapa_pior_hora"] == "separacao"
    assert ind["pct_etapa_pior_hora"] == pytest.approx(50.0)


def test_etapas_que_bateram_a_meta():
    ind = relatorio.calcular_relatorio(turno_exemplo(), DIA, "manha").indicadores
    assert ind["etapas_na_meta"] == 1
    assert ind["etapas_na_meta_nomes"] == "Expedição"


def test_deficit_nao_fica_negativo_quando_supera_meta():
    rel = relatorio.calcular_relatorio(turno_exemplo(), DIA, "manha")
    assert rel.por_etapa.set_index("etapa").loc["expedicao", "deficit"] == 0


def test_turno_da_noite_atravessa_meia_noite():
    df = pd.DataFrame([
        linha(22, "separacao", 100, 100, turno="noite"),
        linha(23, "separacao", 100, 100, turno="noite"),
        linha(0, "separacao", 40, 100, turno="noite"),
        linha(1, "separacao", 100, 100, turno="noite"),
    ])
    rel = relatorio.calcular_relatorio(df, DIA, "noite")
    assert list(rel.por_hora["hora_fmt"]) == ["22:00", "23:00", "00:00", "01:00"]
    assert rel.indicadores["pior_hora"] == "00:00"
    assert rel.indicadores["hora_inicio"] == "22:00"
    assert rel.indicadores["hora_fim"] == "02:00"


def test_empate_fica_com_a_primeira_hora_e_primeira_etapa():
    df = pd.DataFrame([linha(6, "separacao", 80, 100), linha(6, "conferencia", 80, 100),
                       linha(7, "separacao", 80, 100), linha(7, "conferencia", 80, 100)])
    ind = relatorio.calcular_relatorio(df, DIA, "manha").indicadores
    assert ind["pior_hora"] == "06:00"
    assert ind["etapa_mais_lenta"] == "separacao"


def test_meta_zero_nao_quebra():
    df = pd.DataFrame([linha(6, "separacao", 0, 0), linha(6, "conferencia", 50, 100)])
    rel = relatorio.calcular_relatorio(df, DIA, "manha")
    assert rel.por_etapa.set_index("etapa").loc["separacao", "pct_meta"] == 0


def test_turno_inexistente_gera_erro():
    with pytest.raises(ValueError, match="Sem registros"):
        relatorio.calcular_relatorio(turno_exemplo(), DIA, "noite")


def test_turnos_disponiveis_do_mais_recente():
    assert relatorio.turnos_disponiveis(turno_exemplo())[:2] == [(DIA, "tarde"), (DIA, "manha")]


def test_csv_aceita_hora_com_minutos_e_rejeita_invalida(tmp_path):
    ok = tmp_path / "ok.csv"
    pd.DataFrame([linha("06:00", "separacao", 1, 1)]).to_csv(ok, index=False)
    assert dados.ler_produtividade(ok)["hora"].tolist() == [6]
    ruim = tmp_path / "ruim.csv"
    pd.DataFrame([linha("25:00", "separacao", 1, 1)]).to_csv(ruim, index=False)
    with pytest.raises(ValueError, match="hora"):
        dados.ler_produtividade(ruim)


def test_dados_de_exemplo_tem_3_turnos_por_dia_com_8_horas_e_3_etapas():
    df = dados.normalizar_produtividade(dados.gerar_produtividade(DIA, dias=2))
    assert len(df) == 2 * 3 * 8 * 3
    rel = relatorio.calcular_relatorio(df, date(2026, 12, 11), "noite")
    assert rel.indicadores["horas_turno"] == 8
    assert relatorio.turnos_disponiveis(df)[0] == (date(2026, 12, 11), "noite")
