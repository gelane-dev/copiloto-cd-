# Banco de dados (Postgres / Neon)

- `migrations/001_estrutura.sql`: tabelas `operacao`, `transportadoras`, `pedidos`, `produtividade`, com
  restrições de formato. Nenhuma coluna de dado pessoal.
- `migrations/002_papel_api.sql`: o papel `copiloto_api` só lê (SELECT), com timeout de 10 s.
- `exemplos/`: os mesmos dados fictícios em CSV, para abrir no Excel.

Aplicar e carregar (no computador do administrador, com a conexão de dono):

```bash
cd backend
python -m scripts.banco migrar
python -m scripts.banco carregar-exemplo --data 2026-12-14
```

Passo a passo completo em [docs/DEPLOY.md](../docs/DEPLOY.md).
