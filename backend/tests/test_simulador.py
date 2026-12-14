from datetime import datetime

import pandas as pd
import pytest

from copiloto_cd import regras, simulador

AGORA = datetime(2026, 12, 12, 8, 0)
TRANSP = pd.DataFrame({"transportadora": ["Cedo", "Meio"], "horario_corte": ["10:00", "14:00"]})


def pedidos(n_cedo=15, n_meio=0, valor=1000.0):
    linhas = []
    for i in range(n_cedo + n_meio):
        linhas.append({
            "pedido_id": f"p{i:03d}", "marca": "X", "canal": "ecommerce",
            "transportadora": "Cedo" if i < n_cedo else "Meio",
            "data_hora_pedido": "2026-12-11", "prazo_prometido": pd.Timestamp("2026-12-14"),
            "status": "aguardando_separacao", "qtd_itens": 1, "valor_total": valor,
        })
    return pd.DataFrame(linhas)


def test_mais_pessoas_reduz_o_risco():
    # 2 pessoas x 3 ped/h x 2h = 12 de capacidade para 15 pedidos -> 3 em risco.
    # 3 pessoas -> 18 de capacidade -> 0 em risco.
    c = simulador.comparar(pedidos(), TRANSP, pessoas=2, ritmo=3, agora=AGORA, ajuste_pessoas=1)
    assert (c.risco_antes, c.risco_depois) == (3, 0)
    assert c.dif_pedidos == -3
    assert c.dif_valor == pytest.approx(-3000.0)
    assert c.frase == "Com +1 pessoa, os pedidos em risco caem de 3 para 0 (R$ 3 mil protegidos)."


def test_menos_pessoas_aumenta_o_risco():
    # 1 pessoa -> 6 de capacidade -> 9 em risco.
    c = simulador.comparar(pedidos(), TRANSP, pessoas=2, ritmo=3, agora=AGORA, ajuste_pessoas=-1)
    assert (c.risco_antes, c.risco_depois) == (3, 9)
    assert c.dif_pedidos == 6
    assert c.dif_valor == pytest.approx(6000.0)
    assert "sobem de 3 para 9" in c.frase and "R$ 6 mil a mais em risco" in c.frase


def test_pessoas_nunca_ficam_negativas():
    c = simulador.comparar(pedidos(), TRANSP, pessoas=2, ritmo=3, agora=AGORA, ajuste_pessoas=-5)
    assert c.pessoas_depois == 0
    assert c.risco_depois == 15


def test_ritmo_simulado():
    # 2 pessoas x 4 ped/h x 2h = 16 >= 15 -> zera o risco.
    c = simulador.comparar(pedidos(), TRANSP, pessoas=2, ritmo=3, agora=AGORA, ritmo_simulado=4)
    assert c.risco_depois == 0
    assert c.frase.startswith("Com ritmo de 4 pedidos/pessoa/hora, os pedidos em risco caem de 3 para 0")


def test_sem_ajuste_e_igual_ao_plano_normal():
    c = simulador.comparar(pedidos(), TRANSP, pessoas=2, ritmo=3, agora=AGORA)
    normal = regras.calcular_plano(pedidos(), TRANSP, 2, 3, AGORA)
    assert c.risco_antes == c.risco_depois == normal.indicadores["pedidos_em_risco"]
    assert c.frase.startswith("Cenário atual: 3 pedidos em risco")


def test_risco_por_corte_antes_e_depois():
    # Capacidade com 1 pessoa x 2 ped/h: 10:00 -> 4 ; 14:00 -> 12. Fila: 4 Cedo + 10 Meio.
    c = simulador.comparar(pedidos(4, 10), TRANSP, pessoas=1, ritmo=2, agora=AGORA, ajuste_pessoas=1)
    t = c.por_corte.set_index("transportadora")
    assert t.loc["Meio", "em_risco_antes"] == 2
    assert t.loc["Meio", "em_risco_depois"] == 0
    assert t.loc["Meio", "dif_em_risco"] == -2
    assert t.loc["Cedo", "dif_em_risco"] == 0


def test_mesmo_numero_de_risco():
    c = simulador.comparar(pedidos(), TRANSP, pessoas=10, ritmo=3, agora=AGORA, ajuste_pessoas=2)
    assert c.dif_pedidos == 0
    assert c.frase == "Com +2 pessoas, os pedidos em risco continuam em 0."


def test_ajuste_fora_da_faixa_e_rejeitado():
    with pytest.raises(ValueError):
        simulador.comparar(pedidos(), TRANSP, pessoas=2, ritmo=3, agora=AGORA, ajuste_pessoas=6)
    with pytest.raises(ValueError):
        simulador.comparar(pedidos(), TRANSP, pessoas=2, ritmo=3, agora=AGORA, ritmo_simulado=-1)


def test_valor_curto():
    from copiloto_cd.formato import fmt_brl_curto
    assert fmt_brl_curto(52_300) == "R$ 52 mil"
    assert fmt_brl_curto(-4_095_034) == "R$ 4,1 mi"
    assert fmt_brl_curto(950) == "R$ 950"
