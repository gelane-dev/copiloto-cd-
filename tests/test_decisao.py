"""A faixa "Agora" diz ao gestor o que fazer; ela tem de bater com os números do plano."""

import pandas as pd

from copiloto_cd import decisao


def _por_corte(linhas):
    return pd.DataFrame(linhas, columns=["horario_corte", "transportadora", "em_risco", "corte_encerrado"])


def _ind(pessoas=8, necessarias=10, em_risco=417, encerrados=0):
    return {"pessoas_separacao": pessoas, "pessoas_necessarias_sem_risco": necessarias,
            "pedidos_em_risco": em_risco, "pedidos_corte_encerrado": encerrados}


CORTES = _por_corte([("11:00", "Ipê Express", 80, False), ("14:00", "Lince Log", 46, False),
                     ("14:00", "Rota Aurora", 66, False)])


def test_faltam_pessoas_diz_quantas_e_por_onde_comecar():
    d = decisao.decisao_plano(_ind(), CORTES)
    assert d.tom == "risco" and d.rotulo == "Ação agora"
    assert d.titulo == "Faltam 2 pessoas na separação"
    assert "Com 10 pessoas" in d.detalhe and "hoje são 8" in d.detalhe
    assert "Comece pelo corte das 11:00 (Ipê Express): 80 pedidos em risco." in d.detalhe


def test_singular_quando_falta_uma_pessoa():
    assert decisao.decisao_plano(_ind(necessarias=9), CORTES).titulo == "Falta 1 pessoa na separação"


def test_dois_cortes_no_mesmo_horario_somam():
    cortes = _por_corte([("11:00", "Ipê Express", 0, False), ("14:00", "Lince Log", 46, False),
                         ("14:00", "Rota Aurora", 66, False)])
    d = decisao.decisao_plano(_ind(), cortes)
    assert "corte das 14:00 (Lince Log, Rota Aurora): 112 pedidos em risco" in d.detalhe


def test_corte_encerrado_nao_e_onde_comecar():
    cortes = _por_corte([("08:00", "Ipê Express", 30, True), ("14:00", "Lince Log", 5, False)])
    assert "corte das 14:00" in decisao.decisao_plano(_ind(), cortes).detalhe


def test_sem_risco_e_tudo_certo():
    d = decisao.decisao_plano(_ind(em_risco=0, necessarias=6), CORTES)
    assert d.tom == "prazo" and d.rotulo == "Tudo certo"
    assert "8 pessoas" in d.detalhe


def test_equipe_suficiente_mas_corte_ja_passou():
    cortes = _por_corte([("08:00", "Ipê Express", 30, True), ("14:00", "Lince Log", 0, False)])
    d = decisao.decisao_plano(_ind(necessarias=5, em_risco=30, encerrados=30), cortes)
    assert d.tom == "atencao" and d.titulo == "30 pedidos perderam o corte"


def test_todos_os_cortes_passaram():
    cortes = _por_corte([("08:00", "Ipê Express", 30, True)])
    d = decisao.decisao_plano(_ind(necessarias=0, em_risco=30, encerrados=30), cortes)
    assert d.titulo == "Todos os cortes de hoje já passaram"


def test_ritmo_zero_pede_o_ritmo():
    assert decisao.decisao_plano(_ind(necessarias=None), CORTES).titulo == "Informe o ritmo da equipe"


def _rel(pct_lenta, deficit=125):
    return {"etapa_mais_lenta_nome": "Conferência", "pct_etapa_mais_lenta": pct_lenta,
            "deficit_etapa_mais_lenta": deficit, "pior_hora": "22:00", "pct_pior_hora": 79.0, "pct_geral": 92.1}


def test_relatorio_aponta_a_etapa_mais_lenta():
    d = decisao.decisao_relatorio(_rel(87.0))
    assert d.titulo == "Conferência ficou em 87% da meta"
    assert d.tom == "risco" and d.rotulo == "Para o próximo turno"
    assert "125 volumes abaixo da meta" in d.detalhe and "Pior hora: 22:00 (79% da meta)" in d.detalhe


def test_relatorio_perto_da_meta_e_atencao():
    assert decisao.decisao_relatorio(_rel(95.0)).tom == "atencao"


def test_relatorio_todas_na_meta():
    d = decisao.decisao_relatorio(_rel(101.0, 0))
    assert d.tom == "prazo" and d.rotulo == "Turno na meta"
