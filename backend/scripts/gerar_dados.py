"""Gera database/exemplos/pedidos.csv, transportadoras.csv e produtividade.csv com dados fictícios.

Uso:  python scripts/gerar_dados.py   (dentro de backend/) [--data AAAA-MM-DD] [--n 3000] [--seed 42]
"""

import argparse
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from copiloto_cd import dados  # noqa: E402


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=date.fromisoformat, default=date.today(), help="dia de referência (padrão: hoje)")
    p.add_argument("--n", type=int, default=3000, help="quantidade de pedidos")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--saida", type=Path, default=RAIZ.parent / "database" / "exemplos")
    args = p.parse_args()

    args.saida.mkdir(parents=True, exist_ok=True)
    pedidos = dados.gerar_pedidos(args.data, args.n, args.seed)
    pedidos["prazo_prometido"] = pedidos["prazo_prometido"].dt.strftime("%Y-%m-%d")
    pedidos.to_csv(args.saida / "pedidos.csv", index=False)
    dados.gerar_transportadoras().to_csv(args.saida / "transportadoras.csv", index=False)
    produtividade = dados.gerar_produtividade(args.data, seed=args.seed)
    produtividade.to_csv(args.saida / "produtividade.csv", index=False)

    pend = (pedidos["status"] != "expedido").sum()
    print(f"{len(pedidos)} pedidos ({pend} pendentes) e {len(produtividade)} linhas de produtividade "
          f"gravados em {args.saida}")


if __name__ == "__main__":
    main()
