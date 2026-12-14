"""Cálculos do Relatório do Turno. Todo número do relatório nasce aqui.

- Volumes por etapa e total do turno (total = soma das etapas).
- % da meta por etapa = volumes / soma de meta_por_hora das horas trabalhadas × 100.
- Pior hora = hora com menor % da meta somando as etapas.
- Etapa mais lenta = etapa com menor % da meta no turno.
Empates ficam com a primeira (ordem do turno / ordem das etapas).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pandas as pd

ETAPAS = ["separacao", "conferencia", "expedicao"]
NOME_ETAPA = {"separacao": "Separação", "conferencia": "Conferência", "expedicao": "Expedição"}
TURNOS = {"manha": ("Manhã", 6), "tarde": ("Tarde", 14), "noite": ("Noite", 22)}


@dataclass
class RelatorioTurno:
    por_etapa: pd.DataFrame
    por_hora: pd.DataFrame
    indicadores: dict


def nome_turno(turno: str) -> str:
    return TURNOS.get(turno, (turno.capitalize(), 0))[0]


def turnos_disponiveis(df: pd.DataFrame) -> list[tuple[date, str]]:
    """(data, turno) presentes no arquivo, do mais recente para o mais antigo."""
    ordem_turno = {t: i for i, t in enumerate(TURNOS)}
    pares = {(d.date(), t) for d, t in zip(pd.to_datetime(df["data"]), df["turno"])}
    return sorted(pares, key=lambda p: (p[0], ordem_turno.get(p[1], 99)), reverse=True)


def _pct(volumes: float, meta: float) -> float:
    return volumes / meta * 100 if meta > 0 else 0.0


def _ordem_hora(hora: int, turno: str) -> int:
    """Posição da hora dentro do turno (a noite atravessa a meia-noite)."""
    inicio = TURNOS.get(turno, ("", 0))[1]
    return (hora - inicio) % 24


def calcular_relatorio(df: pd.DataFrame, data: date, turno: str) -> RelatorioTurno:
    t = df[(pd.to_datetime(df["data"]).dt.date == data) & (df["turno"] == turno)].copy()
    if t.empty:
        raise ValueError(f"Sem registros para o turno {nome_turno(turno)} de {data:%d/%m/%Y}")
    if (t["meta_por_hora"] < 0).any() or (t["volumes"] < 0).any():
        raise ValueError("volumes e meta_por_hora não podem ser negativos")

    t["hora_num"] = t["hora"].astype(int)
    t["ordem"] = [_ordem_hora(h, turno) for h in t["hora_num"]]
    t["hora_fmt"] = t["hora_num"].map(lambda h: f"{h:02d}:00")

    # ---- por etapa ----
    por_etapa = t.groupby("etapa", as_index=False).agg(
        volumes=("volumes", "sum"),
        meta=("meta_por_hora", "sum"),
        horas=("hora_num", "nunique"),
        pessoas_media=("pessoas", "mean"),
    )
    ordem_etapa = {e: i for i, e in enumerate(ETAPAS)}
    por_etapa["_o"] = por_etapa["etapa"].map(lambda e: ordem_etapa.get(e, 99))
    por_etapa = por_etapa.sort_values(["_o", "etapa"]).drop(columns="_o").reset_index(drop=True)
    por_etapa["etapa_nome"] = por_etapa["etapa"].map(lambda e: NOME_ETAPA.get(e, e))
    por_etapa["pct_meta"] = [_pct(v, m) for v, m in zip(por_etapa["volumes"], por_etapa["meta"])]
    por_etapa["deficit"] = (por_etapa["meta"] - por_etapa["volumes"]).clip(lower=0)
    por_etapa["pessoas_media"] = por_etapa["pessoas_media"].round(1)

    # ---- por hora (somando as etapas) ----
    por_hora = (
        t.groupby(["ordem", "hora_fmt"], as_index=False)
        .agg(volumes=("volumes", "sum"), meta=("meta_por_hora", "sum"))
        .sort_values("ordem")
        .reset_index(drop=True)
    )
    por_hora["pct_meta"] = [_pct(v, m) for v, m in zip(por_hora["volumes"], por_hora["meta"])]

    # Mínimos com desempate pela primeira ocorrência (idxmin já faz isso).
    lenta = por_etapa.loc[por_etapa["pct_meta"].idxmin()]
    pior = por_hora.loc[por_hora["pct_meta"].idxmin()]

    na_pior_hora = t[t["hora_fmt"] == pior["hora_fmt"]].copy()
    na_pior_hora["pct"] = [_pct(v, m) for v, m in zip(na_pior_hora["volumes"], na_pior_hora["meta_por_hora"])]
    na_pior_hora["_o"] = na_pior_hora["etapa"].map(lambda e: ordem_etapa.get(e, 99))
    etapa_pior = na_pior_hora.sort_values("_o").loc[lambda d: d["pct"].idxmin()]

    total_vol = int(por_etapa["volumes"].sum())
    meta_total = int(por_etapa["meta"].sum())
    na_meta = por_etapa[por_etapa["pct_meta"] >= 100]["etapa_nome"].tolist()

    indicadores = {
        "data": data,
        "data_fmt": data.strftime("%d/%m/%Y"),
        "turno": turno,
        "turno_nome": nome_turno(turno),
        "hora_inicio": por_hora["hora_fmt"].iloc[0],
        "hora_fim": f"{(int(por_hora['hora_fmt'].iloc[-1][:2]) + 1) % 24:02d}:00",
        "horas_turno": int(len(por_hora)),
        "total_volumes": total_vol,
        "meta_total": meta_total,
        "pct_geral": _pct(total_vol, meta_total),
        "etapa_mais_lenta": lenta["etapa"],
        "etapa_mais_lenta_nome": lenta["etapa_nome"],
        "pct_etapa_mais_lenta": float(lenta["pct_meta"]),
        "deficit_etapa_mais_lenta": int(lenta["deficit"]),
        "pior_hora": pior["hora_fmt"],
        "pct_pior_hora": float(pior["pct_meta"]),
        "etapa_pior_hora": etapa_pior["etapa"],
        "etapa_pior_hora_nome": NOME_ETAPA.get(etapa_pior["etapa"], etapa_pior["etapa"]),
        "pct_etapa_pior_hora": float(etapa_pior["pct"]),
        "etapas_na_meta": len(na_meta),
        "etapas_na_meta_nomes": ", ".join(na_meta),
    }
    return RelatorioTurno(por_etapa=por_etapa, por_hora=por_hora, indicadores=indicadores)
