"""Formatação de números em pt-BR. Feita em Python para a IA só copiar os textos prontos."""

from __future__ import annotations


def fmt_int(n: int | float) -> str:
    return f"{int(round(n)):,}".replace(",", ".")


def fmt_num(x: float, casas: int = 1) -> str:
    if float(x).is_integer():
        return fmt_int(x)
    return f"{x:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_pct(x: float) -> str:
    return f"{fmt_num(round(x, 1))}%"


def fmt_brl_curto(x: float) -> str:
    """R$ 52 mil, R$ 4,1 mi — para frases. Valores pequenos ficam inteiros."""
    x = abs(x)
    if x >= 1_000_000:
        return f"R$ {fmt_num(round(x / 1_000_000, 1))} mi"
    if x >= 1_000:
        return f"R$ {fmt_int(x / 1_000)} mil"
    return f"R$ {fmt_int(x)}"


def fmt_sinal(n: int) -> str:
    return f"+{n}" if n > 0 else str(n)


def fmt_brl(x: float) -> str:
    s = f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {s}"
