from datetime import datetime

import pandas as pd
import pytest

from copiloto_cd import regras

AGORA = datetime(2026, 12, 12, 8, 0)
HOJE = "2026-12-12"
AMANHA = "2026-12-13"
DEPOIS = "2026-12-14"

TRANSP = pd.DataFrame(
    {"transportadora": ["Cedo", "Meio", "Tarde"], "horario_corte": ["10:00", "14:00", "07:00"]}
)  # "Tarde" tem corte 07:00, que já passou às 08:00


def pedido(pid, transp="Meio", prazo=DEPOIS, valor=100.0, status="aguardando_separacao"):
    return {
        "pedido_id": pid, "marca": "X", "canal": "ecommerce", "transportadora": transp,
        "data_hora_pedido": "2026-12-11 10:00", "prazo_prometido": pd.Timestamp(prazo),
        "status": status, "qtd_itens": 1, "valor_total": valor,
    }


def df(*linhas):
    return pd.DataFrame(list(linhas))


def ordem(fila):
    return list(fila["pedido_id"])


# ---------- ordenação ----------

def test_ordena_por_corte_depois_prazo_depois_valor():
    p = df(
        pedido("meio-barato", "Meio", AMANHA, 50),
        pedido("meio-caro", "Meio", AMANHA, 500),
        pedido("meio-prazo-longe", "Meio", DEPOIS, 900),
        pedido("cedo", "Cedo", DEPOIS, 10),
    )
    fila = regras.montar_fila(p, TRANSP, AGORA)
    assert ordem(fila) == ["cedo", "meio-caro", "meio-barato", "meio-prazo-longe"]
    assert list(fila["posicao"]) == [1, 2, 3, 4]


def test_prazo_hoje_tem_prioridade_maxima_mesmo_com_corte_mais_tarde():
    p = df(pedido("cedo", "Cedo", DEPOIS, 9999), pedido("hoje", "Meio", HOJE, 1))
    fila = regras.montar_fila(p, TRANSP, AGORA)
    assert ordem(fila) == ["hoje", "cedo"]
    assert fila.loc[0, "prioridade_maxima"]


def test_prazo_vencido_tambem_e_prioridade_maxima():
    p = df(pedido("normal", "Cedo", DEPOIS), pedido("vencido", "Meio", "2026-12-10"))
    fila = regras.montar_fila(p, TRANSP, AGORA)
    assert ordem(fila)[0] == "vencido"
    assert fila.loc[0, "prazo_vencido"]


def test_corte_encerrado_vai_para_o_fim():
    p = df(pedido("encerrado", "Tarde", HOJE, 9999), pedido("aberto", "Meio", DEPOIS, 1))
    fila = regras.montar_fila(p, TRANSP, AGORA)
    assert ordem(fila) == ["aberto", "encerrado"]


def test_fila_so_tem_pedidos_que_ainda_precisam_de_separacao():
    p = df(
        pedido("a", status="aguardando_separacao"), pedido("b", status="em_separacao"),
        pedido("c", status="separado"), pedido("d", status="conferido"), pedido("e", status="expedido"),
    )
    assert sorted(ordem(regras.montar_fila(p, TRANSP, AGORA))) == ["a", "b"]


def test_transportadora_sem_corte_gera_erro_claro():
    with pytest.raises(ValueError, match="Fantasma"):
        regras.montar_fila(df(pedido("x", "Fantasma")), TRANSP, AGORA)


# ---------- capacidade e risco ----------

def test_capacidade_e_pessoas_x_ritmo_x_horas():
    # Corte 10:00, agora 08:00 -> 2h. 2 pessoas x 3 ped/h x 2h = 12.
    p = df(*[pedido(f"p{i:02d}", "Cedo", valor=100 - i) for i in range(15)])
    plano = regras.calcular_plano(p, TRANSP, pessoas=2, ritmo=3, agora=AGORA)
    assert plano.fila["capacidade_ate_corte"].iloc[0] == pytest.approx(12)
    assert plano.indicadores["pedidos_em_risco"] == 3
    # Os em risco são os últimos da fila (menor valor).
    assert ordem(plano.em_risco) == ["p12", "p13", "p14"]


def test_capacidade_exata_nao_gera_risco():
    p = df(*[pedido(f"p{i}", "Cedo") for i in range(12)])
    plano = regras.calcular_plano(p, TRANSP, pessoas=2, ritmo=3, agora=AGORA)
    assert plano.indicadores["pedidos_em_risco"] == 0


def test_pedidos_de_corte_anterior_consomem_capacidade_dos_seguintes():
    # 1 pessoa x 2 ped/h. Corte 10:00 (cap. 4) e 14:00 (cap. 12).
    p = df(*[pedido(f"c{i}", "Cedo") for i in range(4)], *[pedido(f"m{i:02d}", "Meio") for i in range(10)])
    plano = regras.calcular_plano(p, TRANSP, pessoas=1, ritmo=2, agora=AGORA)
    # Posições 5..14 para "Meio"; capacidade 12 -> posições 13 e 14 em risco.
    assert plano.indicadores["pedidos_em_risco"] == 2
    corte = plano.por_corte.set_index("transportadora")
    assert corte.loc["Cedo", "em_risco"] == 0
    assert corte.loc["Meio", "em_risco"] == 2


def test_corte_encerrado_sempre_em_risco():
    plano = regras.calcular_plano(df(pedido("x", "Tarde")), TRANSP, pessoas=50, ritmo=50, agora=AGORA)
    assert plano.indicadores["pedidos_em_risco"] == 1
    assert plano.indicadores["pedidos_corte_encerrado"] == 1


def test_sem_pessoas_tudo_em_risco():
    p = df(pedido("a", "Cedo"), pedido("b", "Meio"))
    plano = regras.calcular_plano(p, TRANSP, pessoas=0, ritmo=15, agora=AGORA)
    assert plano.indicadores["pedidos_em_risco"] == 2


def test_parametros_negativos_sao_rejeitados():
    with pytest.raises(ValueError):
        regras.calcular_plano(df(pedido("a")), TRANSP, pessoas=-1, ritmo=10, agora=AGORA)


# ---------- indicadores ----------

def test_indicadores_principais():
    p = df(
        pedido("a", "Cedo", HOJE, 300), pedido("b", "Meio", DEPOIS, 200),
        pedido("c", status="conferido", valor=50), pedido("d", status="expedido"),
    )
    ind = regras.calcular_plano(p, TRANSP, pessoas=1, ritmo=0.5, agora=AGORA).indicadores
    # cap. Cedo = 1 x 0,5 x 2h = 1 -> "a" ok; cap. Meio = 3 -> "b" (posição 2) ok.
    assert ind["total_pendentes"] == 3
    assert ind["pendentes_na_fila_separacao"] == 2
    assert ind["pendentes_ja_separados"] == 1
    assert ind["pedidos_prioridade_maxima"] == 1
    assert ind["pedidos_em_risco"] == 0
    assert ind["valor_em_risco"] == 0
    assert ind["proximo_corte"] == "10:00"


def test_valor_em_risco_soma_so_os_pedidos_em_risco():
    p = df(pedido("a", "Cedo", valor=300), pedido("b", "Cedo", valor=200), pedido("c", "Cedo", valor=100))
    plano = regras.calcular_plano(p, TRANSP, pessoas=1, ritmo=0.5, agora=AGORA)  # cap. 1
    assert plano.indicadores["valor_em_risco"] == pytest.approx(300.0)  # b + c
    assert plano.por_corte.loc[0, "valor_em_risco"] == pytest.approx(300.0)


def test_pessoas_necessarias_para_zerar_risco():
    # 15 pedidos no corte das 10:00 (2h), ritmo 3 -> precisa de 15/(3x2) = 2,5 -> 3 pessoas.
    p = df(*[pedido(f"p{i}", "Cedo") for i in range(15)])
    plano = regras.calcular_plano(p, TRANSP, pessoas=2, ritmo=3, agora=AGORA)
    assert plano.indicadores["pessoas_necessarias_sem_risco"] == 3
    com_3 = regras.calcular_plano(p, TRANSP, pessoas=3, ritmo=3, agora=AGORA)
    assert com_3.indicadores["pedidos_em_risco"] == 0


def test_pessoas_necessarias_exatas_nao_arredonda_para_cima():
    p = df(*[pedido(f"p{i}", "Cedo") for i in range(12)])  # 12/(3x2) = 2
    plano = regras.calcular_plano(p, TRANSP, pessoas=1, ritmo=3, agora=AGORA)
    assert plano.indicadores["pessoas_necessarias_sem_risco"] == 2

