# Arquitetura

## Visão geral

Três partes independentes, cada uma no serviço gratuito mais adequado:

| Parte | Tecnologia | Hospedagem | Responsabilidade |
|---|---|---|---|
| Frontend | Next.js 16, React 19, TypeScript | Vercel | Telas, e a ponte segura que conversa com a API |
| API | Python 3.13, FastAPI, pandas | Render | Regras de negócio, IA, exportação Excel |
| Banco | PostgreSQL 17 | Neon | Pedidos, transportadoras e produtividade |

```
 Navegador
    │  só fala com o próprio site (CSP connect-src 'self')
    ▼
 Vercel ─ Next.js
    │  páginas estáticas + rota /api/copiloto/* (ponte)
    │  acrescenta o API_TOKEN (segredo do servidor) e um id anônimo do visitante
    ▼  HTTPS
 Render ─ FastAPI
    │  token → limite de uso → validação → serviço → regras
    ├──TLS (sslmode=require), papel só-leitura──▶ Neon ─ Postgres
    └──HTTPS, só totais agregados────────────────▶ IA gratuita (Gemini, Groq, OpenRouter)
```

## Backend em camadas

```
backend/
├── copiloto_cd/        regras de negócio puras (sem HTTP, sem banco) ─ testadas isoladamente
│   ├── regras.py       fila de separação, risco por corte, pessoas necessárias
│   ├── simulador.py    "e se" com mais/menos pessoas ou outro ritmo
│   ├── relatorio.py    produtividade do turno por etapa e por hora
│   ├── decisao.py      a frase "o que fazer agora" do topo de cada tela
│   ├── ia.py           monta os fatos para a IA e o texto padrão
│   ├── perguntas.py    totais do dia para o chat (só agregados) e resposta numa chamada só
│   ├── importar.py     lê a planilha do gestor (qualquer formato) e organiza no formato do plano
│   ├── llm.py          provedores gratuitos, troca de modelo quando um falha, checagem de números
│   └── exportar.py     planilhas Excel
├── repositorio/        de onde vêm os dados
│   ├── postgres.py     Neon: consultas fixas, só leitura, TLS obrigatório, cache curto
│   └── exemplo.py      dados fictícios em memória (desenvolvimento e testes)
├── api/                camada HTTP
│   ├── config.py       configuração por variáveis de ambiente, validada ao subir
│   ├── seguranca.py    token, limite de uso, cabeçalhos de segurança
│   ├── servicos.py     casos de uso: junta repositório e regras, converte para JSON, cache dos textos
│   ├── planilhas.py    planilhas enviadas: só em memória, presas a quem enviou, expiram em 2 h
│   ├── rotas.py        endpoints e validação de entrada
│   └── main.py         monta a aplicação e trata erros sem vazar detalhes
├── scripts/banco.py    migrações e carga de exemplo (roda no computador do administrador)
└── tests/              162 testes (regras, IA, chat, importação, simulador, Excel, API e segurança)
```

Regra de dependência: `api` → `repositorio` → `copiloto_cd`. As regras não conhecem HTTP nem banco; por isso
dá para trocar o Streamlit antigo pelo Next.js sem mexer em uma linha das contas.

## Endpoints

| Método | Caminho | Limite | O que devolve |
|---|---|---|---|
| GET | `/api/saude` | — | `{ok: true}` para o Render saber que a API está no ar |
| GET | `/api/status` | geral | data de referência, origem dos dados, IA ativa |
| GET | `/api/plano` | geral | indicadores, decisão, risco por corte, fila priorizada |
| GET | `/api/plano/resumo` | texto | texto para a liderança |
| GET | `/api/plano/simulacao` | geral | antes × depois com outra equipe ou outro ritmo |
| GET | `/api/plano/excel` | texto | planilha do plano |
| GET | `/api/relatorio/turnos` | geral | turnos disponíveis |
| GET | `/api/relatorio` | geral | indicadores, decisão, etapas, horas |
| GET | `/api/relatorio/texto` | texto | texto do turno para WhatsApp |
| GET | `/api/relatorio/excel` | texto | planilha do turno |
| POST | `/api/perguntas` | IA | resposta do chat |
| POST | `/api/planilhas` | planilha | recebe o arquivo do gestor (corpo bruto, até 4 MB) e devolve o que foi entendido |
| GET | `/api/planilhas/{id}` | geral | estado da planilha: colunas, cortes, avisos |
| POST | `/api/planilhas/{id}/ajustes` | geral | corrige uma coluna ou informa um horário de corte |
| DELETE | `/api/planilhas/{id}` | geral | apaga a planilha na hora |

As rotas do plano e o chat aceitam `planilha=<id>`: o mesmo cálculo roda sobre os pedidos do gestor.

Limites padrão por visitante, por minuto: 120 (geral), 30 (texto), 8 (IA) e 6 (planilha).

## Planilha do gestor

`importar.py` aceita CSV/TXT/TSV (qualquer separador, UTF-8 ou Windows-1252), Excel (`.xlsx`, `.xlsm`,
`.xls`), ODS e JSON. Ele descobre o formato pelo conteúdo, não pela extensão, e então:

1. Escolhe a aba com mais cara de pedidos e acha a linha de cabeçalho (títulos acima dela são ignorados).
2. Liga cada coluna a um campo do plano pelo nome ("Nº do Pedido", "Transp.", "Situação"…) e, para a
   situação, também pelo conteúdo.
3. Converte valores (R$ 1.234,56 ou 1,234.56), datas (dd/mm, ISO ou número de série do Excel) e
   situações ("Pendente", "Faturado", "Em separação"…). Cancelados e devolvidos saem do plano.
4. Junta linhas repetidas do mesmo pedido (planilha por item) num pedido só.
5. Usa um padrão quando falta coluna (ex.: sem prazo = prazo hoje) e avisa na tela.

O horário de corte vem, nessa ordem: do que o gestor digita na tela, de uma coluna da planilha ou do
cadastro de transportadoras. Sem corte para alguma transportadora, a API pede o horário antes de calcular.

## Velocidade das respostas

- **Chat numa chamada só:** a API manda à IA todos os totais do dia junto com a pergunta (cerca de 3 mil
  tokens), em vez de deixar a IA pedir ferramenta por ferramenta. Caiu de 11–13 s para 3–5 s.
- **Cache pela versão dos dados:** textos e respostas ficam guardados por 6 h, com a versão dos dados na
  chave; se o banco muda, a versão muda e nada velho aparece. Falhas e textos padrão não são guardados.
- **Aquecimento:** ao subir e a cada 30 min, a API deixa prontos o resumo do plano, o relatório do
  turno e as respostas das perguntas sugeridas (0,1 s em vez de 3–5 s). Desligue com `AQUECER=0`.
- **API acordada:** `.github/workflows/manter-api-acordada.yml` chama `/api/saude` a cada 10 min.

## Banco

`database/migrations/001_estrutura.sql` cria `operacao`, `transportadoras`, `pedidos` e `produtividade`, com
restrições (`CHECK`) que recusam dados fora do formato. `002_papel_api.sql` dá ao papel `copiloto_api` só
`SELECT`, com `statement_timeout` de 10 s e transações só de leitura.

`operacao.data_referencia` guarda o "dia da operação". A API calcula tudo em relação a essa data, para a
demonstração continuar coerente nos dias seguintes.

## Por que estas escolhas

- **Next.js no Vercel**: telas rápidas e uma rota de servidor que guarda o token, sem precisar de outro serviço.
- **FastAPI no Render**: reaproveita todo o código Python e os testes da versão anterior; validação automática
  com pydantic.
- **Neon**: Postgres gerenciado, gratuito, com TLS e papéis de acesso.
- **IA gratuita com reserva**: se o modelo principal estiver sobrecarregado, a API tenta o próximo. Se nenhum
  responder, entra o texto padrão. A tela nunca fica vazia.
