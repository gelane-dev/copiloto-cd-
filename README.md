# Copiloto do CD

Apoio ao gestor de um centro de distribuição de moda, em três abas:

- **Plano do Dia** (começo do turno): quantos pedidos estão pendentes, quais vão perder o corte
  da transportadora com a equipe de hoje e em que ordem separar.
- **Relatório do Turno** (fim do turno): volumes e % da meta por etapa, pior hora e etapa mais lenta,
  com um texto curto pronto para colar no WhatsApp ou no e-mail da liderança.
- **Pergunte ao Copiloto**: perguntas em português ("qual marca concentra o maior valor em risco?"),
  respondidas pela IA consultando só totais calculados pelo app. Precisa de uma IA conectada.

Todas as contas são feitas em Python. A IA só redige o texto a partir dos números já calculados.
Todo número do texto da IA precisa existir nos dados que ela recebeu. Se aparecer um número que
não está lá, o app pede correção uma vez; se a IA insistir, o texto dela é descartado e entra o template.

## Como rodar
```bash
pip install -r requirements.txt
python scripts/gerar_dados.py        # opcional: grava os CSVs de exemplo em data/
streamlit run app.py
python -m pytest                     # testes
```

No Windows, o atalho **`Abrir Copiloto do CD.bat`** (duplo clique) sobe o app e abre o navegador em
`http://localhost:8502/?hora=08:00`, com os números do exemplo fixos (bom para apresentar).

## Telas
| Plano do Dia | Relatório do Turno |
|---|---|
| ![Plano do Dia no notebook](docs/prints/plano-do-dia.png) | ![Relatório do Turno no notebook](docs/prints/relatorio-do-turno.png) |
| ![Plano do Dia no celular](docs/prints/plano-do-dia-celular.png) | ![Relatório do Turno no celular](docs/prints/relatorio-do-turno-celular.png) |

Visual: off-white, preto e areia, com um azul-tinta discreto para ações e aba ativa. Títulos e números grandes
em Bodoni Moda; texto e tabelas em Hanken Grotesk (Google Fonts). Vermelho só para "em risco"; verde só para
"no prazo". Tema em `.streamlit/config.toml`; CSS, cabeçalho, cartões e gráfico em `copiloto_cd/visual.py`.

Links diretos: `?aba=relatorio` abre o Relatório do Turno; `?hora=08:00` fixa a hora de referência do plano
(ex.: `http://localhost:8501/?hora=08:00`).

## IA gratuita (opcional): onde conectar as APIs
Há três jeitos de conectar uma chave. Use o que for mais prático:

1. **Na tela (mais rápido):** abra a barra lateral (seta `>>` no canto superior esquerdo) e, em
   **Inteligência artificial > Conectar chaves de API**, cole a chave. Vale só para aquela sessão do navegador.
2. **No arquivo `.streamlit/secrets.toml` (recomendado para o dia a dia):** copie
   `.streamlit/secrets.toml.example` para `.streamlit/secrets.toml` e cole as chaves. O arquivo está no
   `.gitignore`, então as chaves não vão para o Git.
3. **Por variável de ambiente**, antes de abrir o app (PowerShell):
   ```powershell
   $env:GEMINI_API_KEY="sua-chave-gemini"; $env:GROQ_API_KEY="sua-chave-groq"; streamlit run app.py
   ```

Depois, na barra lateral, escolha o **Provedor** e o **Modelo**; o texto é reescrito com a IA escolhida.
"Sem IA (texto padrão)" está sempre disponível. O botão **Atualizar lista de IAs** procura de novo as chaves e o Ollama.

| Provedor | Chave | Observação |
|---|---|---|
| Google Gemini | `GEMINI_API_KEY` (grátis em aistudio.google.com) | Recomendado: melhor português da camada gratuita. Usa o Gemini Flash estável mais novo. |
| Groq | `GROQ_API_KEY` (grátis em console.groq.com) | Muito rápido. Prefere `openai/gpt-oss-120b` ou `llama-3.3-70b-versatile`. |
| OpenRouter | `OPENROUTER_API_KEY` (grátis em openrouter.ai) | Lista só os modelos gratuitos (final `:free`): DeepSeek, Llama, Qwen, Gemma… |
| Ollama (local) | não precisa; basta o Ollama rodando em `OLLAMA_HOST` (padrão `http://localhost:11434`) | Sem internet. Escolha o modelo com `OLLAMA_MODEL` (ex.: `qwen2.5:7b`). Lento sem GPU. |

`COPILOTO_MODELO` define o modelo padrão do primeiro provedor. Se uma chave estiver errada,
aquele provedor some da lista com um aviso e os outros continuam funcionando.

### Se a IA não responder
- **Modelo sobrecarregado ou lento:** o app espera até 30 s por tentativa e, se o modelo responder
  503/429/404 ou demorar, **troca sozinho** para outro modelo do mesmo provedor (no Gemini, um "flash-lite").
  O modelo que funcionou é lembrado por 10 minutos, e o texto mostra qual modelo respondeu de fato.
- **Todos os modelos sobrecarregados:** aparece o aviso "está sobrecarregado agora" e entra o texto padrão.
  Espere alguns minutos ou escolha outro modelo/provedor na barra lateral.
- **Chave errada (401/403):** o aviso pede para conferir a chave; o app não fica tentando outros modelos.
- Chave colocada em variável de ambiente ou no `secrets.toml` só vale depois de **reiniciar o app**.
  Pela barra lateral ("Conectar chaves de API") vale na hora.

## Exemplo de uso
**Plano do Dia.** Com os dados de exemplo, 8 pessoas a 15 pedidos/pessoa/hora, a partir das 08:00:
1.558 pedidos pendentes, 1.278 na fila de separação, 417 em risco de perder o corte,
e seriam necessárias 10 pessoas para não perder nenhum corte. O app mostra a ordem de separação
(com download em CSV) e o resumo do dia.

**Simulador “E se”** (no Plano do Dia). Ajuste as pessoas na separação (de -5 a +5) e o ritmo médio.
O app recalcula na hora os pedidos em risco antes e depois, a diferença em quantidade e em R$ e o risco
por corte, com uma frase como: *“Com +2 pessoas, os pedidos em risco caem de 417 para 0 (R$ 4,1 mi protegidos).”*
O simulador não tem regra própria: roda o mesmo cálculo do plano duas vezes e compara.

**Exportação em Excel.** No Plano do Dia, **Baixar plano do dia (Excel)** gera `plano_do_dia_AAAA-MM-DD.xlsx`
com duas abas: *Ordem de separação* (posição na fila, pedido, marca, canal, transportadora, horário de corte,
prazo, itens, valor e status de risco, com os pedidos em risco em vermelho) e *Resumo* (total pendente,
total em risco, risco por transportadora e o resumo do dia). No Relatório do Turno, **Baixar relatório (Excel)**
gera `relatorio_do_turno_AAAA-MM-DD_turno.xlsx` com os indicadores por etapa e o texto do relatório.

**Relatório do Turno.** Escolha o turno (ex.: Manhã de ontem). O app mostra volumes e % da meta por etapa,
a tabela hora a hora e um texto como:
```
*Relatório do Turno – Manhã 11/12/2026*
Resultado: 3.202 volumes movimentados, 92% da meta. Por etapa: Separação 991 (91,8%); ...
O que atrasou: Expedição foi a etapa mais lenta (89,8% da meta, 147 volumes abaixo). Pior hora: 10:00 ...
Ponto de atenção para o próximo turno: reforçar a expedição e acompanhar o ritmo hora a hora.
```
O botão **Copiar relatório** põe o texto na área de transferência (os asteriscos viram negrito no WhatsApp).

## Pergunte ao Copiloto
A IA **não lê a planilha**. Ela usa *function calling*: pede ao app uma das consultas abaixo, e o Python
devolve só números agregados, já formatados em pt-BR. Nenhum pedido individual ou dado de cliente sai do app.

| Consulta | O que devolve |
|---|---|
| `resumo_geral` | Pendentes, fila de separação, pedidos e valor em risco, pessoas necessárias. |
| `risco_por_marca` | Por marca: na fila, em risco, valor em risco. |
| `risco_por_transportadora` | Por transportadora e corte: na fila, em risco, valor em risco, se o corte já passou. |
| `risco_por_canal` | Por canal (e-commerce, loja, atacado): na fila, em risco, valor em risco. |
| `produtividade_turno` | Do turno escolhido no Relatório: volumes e % da meta por etapa, etapa mais lenta, pior hora. |

Regras:
- No máximo 3 rodadas de consultas por pergunta; na última, a IA é obrigada a responder.
- A resposta só pode citar números que vieram das consultas (ou da própria pergunta). Se citar outro, o app
  pede correção uma vez; se insistir, mostra "Não consegui responder com segurança…".
- Sem o dado ("qual o CPF do cliente?", "e o mês passado?"), a resposta é "Não tenho essa informação nos dados do dia."
- Abaixo de cada resposta aparecem as consultas usadas e qual IA redigiu.
- Interface de chat (como ChatGPT/Claude): pergunta à direita num balão escuro, resposta à esquerda, campo de
  mensagem embaixo e botão "Nova conversa". Com a conversa vazia, aparece uma tela de boas-vindas com três
  perguntas de exemplo clicáveis. Sem IA conectada, a aba explica como conectar e o resto do app segue funcionando.
- Cada pergunta é respondida sozinha: a IA não usa as perguntas anteriores como contexto (evita que um número
  de uma resposta antiga contamine a próxima).
- Funciona com os modelos que aceitam *tools* (Gemini, Groq, a maioria dos modelos do OpenRouter e Ollama
  com modelos como `qwen2.5`/`llama3.1`).

## Regras de negócio
**Plano do Dia**
- Pendente: qualquer status diferente de `expedido`.
- Fila de separação: `aguardando_separacao` e `em_separacao` (`separado`/`conferido` já passaram da separação).
- Ordem: prazo prometido para hoje (ou vencido) primeiro, depois corte mais cedo, prazo mais próximo e maior valor.
  Pedidos de transportadoras cujo corte de hoje já passou vão para o fim e contam como em risco.
- Capacidade até o corte = pessoas × ritmo × horas restantes até o corte.
- Em risco: o pedido na posição *k* da fila está em risco se *k* > capacidade até o seu corte.

**Relatório do Turno**
- Total do turno = soma dos volumes das três etapas.
- % da meta da etapa = volumes ÷ soma de `meta_por_hora` das horas do turno × 100.
- Pior hora = hora com menor % da meta, somando as etapas.
- Etapa mais lenta = etapa com menor % da meta no turno. Empates ficam com a primeira.
- Turnos: manhã 06:00–14:00, tarde 14:00–22:00, noite 22:00–06:00 (a noite é registrada na data em que começa).

## Arquivos
| Arquivo | O que faz |
|---|---|
| `app.py` | Interface Streamlit com as três abas, seletor de IA e modelo, e botão de copiar. |
| `Abrir Copiloto do CD.bat` | Atalho do Windows: sobe o app e abre o navegador pronto para apresentar. |
| `copiloto_cd/dados.py` | Gera os dados simulados (pedidos, transportadoras, produtividade) e lê/valida os CSVs. |
| `copiloto_cd/regras.py` | Regras do Plano do Dia: fila, capacidade, risco e indicadores. |
| `copiloto_cd/relatorio.py` | Cálculos do Relatório do Turno: volumes, % da meta, pior hora, etapa mais lenta. |
| `copiloto_cd/ia.py` | Fatos e templates dos dois textos (resumo do dia e relatório do turno). |
| `copiloto_cd/llm.py` | Lista as IAs gratuitas configuradas (Gemini, Groq, OpenRouter, Ollama) e seus modelos, chama a IA (trocando de modelo se o escolhido estiver sobrecarregado) e barra números inventados. |
| `copiloto_cd/visual.py` | Visual: CSS (tokens em 3 camadas), cabeçalho com data e estado do sistema, faixa "Agora", cartões de indicadores e gráfico de risco por corte. |
| `copiloto_cd/decisao.py` | A decisão do momento (faixa "Agora"): quantas pessoas faltam e por qual corte começar; no relatório, a etapa a reforçar. |
| `.streamlit/config.toml` | Tema (cores, fontes do Google Fonts, cantos). |
| `.streamlit/secrets.toml.example` | Modelo para guardar as chaves de API fora do código. |
| `docs/prints/` | Prints das telas principais (notebook e celular). |
| `copiloto_cd/formato.py` | Formatação de números, percentuais e reais em pt-BR. |
| `scripts/gerar_dados.py` | Grava `data/pedidos.csv`, `data/transportadoras.csv` e `data/produtividade.csv`. |
| `copiloto_cd/simulador.py` | Simulador “E se”: compara o plano atual com um cenário de pessoas/ritmo ajustados. |
| `copiloto_cd/exportar.py` | Gera os arquivos Excel (openpyxl) do Plano do Dia e do Relatório do Turno. |
| `tests/test_regras.py` | Testes do Plano do Dia. |
| `tests/test_exportar.py` | Testes dos Excel: colunas, destaque em vermelho, aba de resumo, nomes de arquivo. |
| `copiloto_cd/perguntas.py` | Pergunte ao Copiloto: as 5 consultas agregadas, o laço de function calling com limite de rodadas e a trava de números. |
| `tests/test_perguntas.py` | Testes do Pergunte ao Copiloto com uma IA falsa: consultas, só agregados, limite de rodadas, número inventado, "não tenho essa informação". |
| `tests/test_simulador.py` | Testes do simulador (mais pessoas, menos pessoas, ritmo, por corte). |
| `tests/test_relatorio.py` | Testes dos cálculos do Relatório do Turno e da leitura do CSV. |
| `tests/test_ia.py` | Testes da trava contra números inventados, da escolha de modelo e dos templates. |
