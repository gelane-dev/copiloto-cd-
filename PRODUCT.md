# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
Gestor de logística de um centro de distribuição de um grupo de moda (várias marcas, canais e-commerce, loja e atacado). Usa o app sozinho, no notebook, no começo do turno (planejar a separação) e no fim do turno (reportar à liderança). Também abre no celular para consultas rápidas.

## Product Purpose
Dar ao gestor, em minutos, a leitura do dia: quantos pedidos estão pendentes, quais vão perder o corte das transportadoras com a equipe disponível, em que ordem separar, o que acontece se mudar a equipe, e um relatório do turno pronto para mandar à liderança. Sucesso: o gestor decide a escala e a ordem de separação sem abrir planilha e manda o relatório sem reescrever nada.

## Positioning
Toda conta é feita em Python com regras explícitas e testadas; a IA (gratuita, opcional) só redige textos a partir de números agregados e é barrada se citar um número que não está nos dados.

## Operating Context
Início e fim de turno num escritório de CD. Entradas: pedidos.csv, transportadoras.csv, produtividade.csv (ou dados de exemplo). Saídas: tela, Excel (.xlsx) e texto para WhatsApp/e-mail. Stack: Python, pandas, Streamlit, openpyxl.

## Capabilities and Constraints
- Abas: Plano do Dia (com simulador "E se"), Relatório do Turno, Pergunte ao Copiloto (perguntas livres respondidas só com totais calculados).
- Sem banco de dados. Sem chave de API, tudo funciona exceto os textos de IA (template).
- Termos do domínio: pendente, fila de separação, corte da transportadora, em risco, no prazo, prioridade máxima, etapa (separação, conferência, expedição), meta por hora.

## Brand Commitments
- Nome: "Copiloto do CD".
- Visual (pinado pelo usuário): elegante e limpo, inspirado no universo de moda premium; muito espaço em branco; tipografia refinada (uma serifada elegante para títulos, uma sem serifa para o texto, ambas do Google Fonts); paleta sóbria off-white, preto e areia, com uma cor de destaque discreta.
- Vermelho só para "em risco"; verde só para "no prazo".
- Sem emojis na interface.
- Não usar logos, nomes ou cores oficiais de empresas reais.

## Evidence on Hand
Dados simulados com marcas e transportadoras fictícias (copiloto_cd/dados.py). Não há dados reais de clientes, depoimentos ou métricas de negócio; não inventar.

## Product Principles
- Python calcula, a IA só escreve.
- A leitura do risco vem antes de qualquer outra coisa na tela.
- O app nunca quebra com entrada inválida: mostra um aviso.
