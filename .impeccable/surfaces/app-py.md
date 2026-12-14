---
version: 1
slug: "app-py"
primary_target: "app.py"
related_targets: []
---

# Surface brief: Copiloto do CD (app.py)

- Scope: whole Streamlit app (Plano do Dia, Relatório do Turno, later Pergunte ao Copiloto).
- Mode: Operate.
- Audience/job: logistics manager of a fashion group, alone on a laptop at shift start/end; also phone for quick checks.
- Constraints: Streamlit components only (theme config.toml + injected CSS + st.html blocks); no emojis; no real brands; red only "em risco", green only "no prazo".
- Open decisions: none.

## Direction contract

THESIS: A distribution-center control screen that reads like a fashion house's internal line sheet: calm, exact, white space doing the hierarchy. Refuses the category default of grey SaaS dashboards with blue gradients and icon tiles.

OWN-WORLD: Off-white ground #FAF8F4, ink #141414, warm secondary ink #5E5850, sand #C8B89A for hairlines and the sidebar (#EFE8DC), one discreet accent ink-blue #2C3E5C for primary actions and the selected tab. Bodoni Moda for page titles and the big KPI figures; Hanken Grotesk for everything else, tabular figures in tables. Square-ish cards (4px radius), hairline borders, no shadows beyond a soft 0 1px 2px. Red #A8322D only for "em risco", green #2A9D7A (text #1F6F57) only for "no prazo".

STORY: The manager sees today's date and the three risk numbers first, reads the summary, simulates staffing, then works the queue or downloads the Excel; at shift end copies the report.

FIRST VIEWPORT: Header row: "Copiloto do CD" in Bodoni Moda left, today's date right, hairline below. Text tabs under it (Plano do Dia / Relatório do Turno). Then three KPI cards in one row (Pendentes, Em risco, Valor em risco) with 44px Bodoni figures and small uppercase-free labels; risk card figure in red when > 0. Below: summary text block. Inputs collapsed in an expander above the cards.

FORM: Signature move: risk by cut-off drawn as a show running order: one row per cut-off time and carrier, time set in Bodoni Moda, a stacked bar no prazo / em risco. seed: none (pinned) "Visual elegante e limpo, inspirado no universo de moda premium: muito espaço em branco, tipografia refinada, paleta sóbria (off-white, preto, areia) com uma cor de destaque discreta" + "cartões de indicadores no topo (pendentes, em risco, valor em risco) com números grandes; cabeçalho com 'Copiloto do CD' e a data do dia".

FINISH: "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance"
