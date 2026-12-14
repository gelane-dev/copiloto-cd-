// Cliente do navegador: só chama /api/copiloto/... (a ponte no servidor deste mesmo site).

export type Tom = "risco" | "atencao" | "prazo";
export type Decisao = { rotulo: string; titulo: string; detalhe: string; tom: Tom };

export type Status = { data_referencia: string; dados: "banco" | "exemplo"; ia: string | null; perguntas_exemplo: string[] };

export type Corte = {
  horario_corte: string; transportadora: string; pedidos_na_fila: number; em_risco: number;
  valor_em_risco: number; capacidade_ate_corte: number; corte_encerrado: boolean;
};
export type ItemFila = {
  posicao: number; pedido_id: string; marca: string; canal: string; transportadora: string; horario_corte: string;
  prazo_prometido: string; qtd_itens: number; valor_total: number; status: string; em_risco: boolean;
};
export type Plano = {
  data_referencia: string;
  origem: "banco" | "exemplo" | "planilha";
  indicadores: {
    hora_referencia: string; data_referencia: string; pessoas_separacao: number; capacidade_por_hora: number;
    total_pendentes: number; pendentes_na_fila_separacao: number; pedidos_em_risco: number; valor_em_risco: number;
    pedidos_prioridade_maxima: number; pedidos_prazo_vencido: number; pessoas_necessarias_sem_risco: number | null;
    proximo_corte: string | null;
  };
  decisao: Decisao;
  por_corte: Corte[];
  fila: { total: number; itens: ItemFila[] };
};
export type Texto = { texto: string; origem: string; aviso: string | null };
export type Simulacao = {
  frase: string; risco_antes: number; risco_depois: number; pessoas_depois: number; ritmo_depois: number;
  dif_pedidos: number; dif_valor: number;
};
export type Turno = { data: string; turno: string; nome: string };
export type Relatorio = {
  indicadores: {
    data_fmt: string; turno_nome: string; hora_inicio: string; hora_fim: string; total_volumes: number;
    meta_total: number; pct_geral: number; etapa_mais_lenta_nome: string; pct_etapa_mais_lenta: number;
    pior_hora: string; pct_pior_hora: number;
  };
  decisao: Decisao;
  por_etapa: { etapa: string; etapa_nome: string; volumes: number; meta: number; pct_meta: number; deficit: number; pessoas_media: number }[];
  por_hora: { hora_fmt: string; volumes: number; meta: number; pct_meta: number }[];
};
export type RespostaChat = { texto: string; consultas: string[]; aviso: string | null; ia: string };

export type Cenario = { pessoas: number; ritmo: number; hora: string };

export class ErroApi extends Error {
  constructor(public status: number, mensagem: string) {
    super(mensagem);
  }
}

const BASE = "/api/copiloto";

export function qs(params: Record<string, string | number | boolean | undefined | null>): string {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== "") p.set(k, String(v));
  const s = p.toString();
  return s ? `?${s}` : "";
}

async function tratar<T>(r: Response): Promise<T> {
  if (r.ok) return (await r.json()) as T;
  let msg = "Não foi possível falar com o servidor.";
  try {
    msg = (await r.json()).detail ?? msg;
  } catch {
    /* resposta sem JSON */
  }
  throw new ErroApi(r.status, msg);
}

export async function obter<T>(caminho: string, params: Parameters<typeof qs>[0] = {}, signal?: AbortSignal): Promise<T> {
  return tratar<T>(await fetch(`${BASE}/${caminho}${qs(params)}`, { signal, cache: "no-store" }));
}

export async function perguntar(corpo: Cenario & { pergunta: string; data?: string; turno?: string; planilha?: string }): Promise<RespostaChat> {
  return tratar<RespostaChat>(
    await fetch(`${BASE}/perguntas`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(corpo),
    }),
  );
}

// ---------- planilha do gestor
export type EstadoPlanilha = {
  id: string; arquivo: string; aba: string | null; data_referencia: string; linhas_lidas: number; pedidos: number;
  pendentes: number; colunas: string[]; campos: { campo: string; nome: string; coluna: string | null }[];
  cortes: { transportadora: string; horario: string | null }[]; faltam_cortes: string[]; avisos: string[];
  pronta: boolean; expira_em_min: number;
};

export async function enviarPlanilha(arquivo: File): Promise<EstadoPlanilha> {
  return tratar<EstadoPlanilha>(
    await fetch(`${BASE}/planilhas`, {
      method: "POST",
      headers: { "content-type": "application/octet-stream", "x-arquivo-nome": encodeURIComponent(arquivo.name) },
      body: arquivo,
    }),
  );
}

export async function ajustarPlanilha(
  id: string, ajustes: { mapeamento?: Record<string, string | null>; cortes?: Record<string, string> },
): Promise<EstadoPlanilha> {
  return tratar<EstadoPlanilha>(
    await fetch(`${BASE}/planilhas/${id}/ajustes`, {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(ajustes),
    }),
  );
}

export async function verPlanilha(id: string): Promise<EstadoPlanilha> {
  return tratar<EstadoPlanilha>(await fetch(`${BASE}/planilhas/${id}`, { cache: "no-store" }));
}

export async function removerPlanilha(id: string): Promise<void> {
  await fetch(`${BASE}/planilhas/${id}`, { method: "DELETE" });
}

export function urlExcel(caminho: "plano/excel" | "relatorio/excel", params: Parameters<typeof qs>[0]): string {
  return `${BASE}/${caminho}${qs(params)}`;
}

// ---------- formatação pt-BR
const int = new Intl.NumberFormat("pt-BR");
const moeda = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 });
export const fmt = {
  int: (n: number) => int.format(Math.round(n)),
  moeda: (n: number) => moeda.format(n),
  moedaCurta: (n: number) =>
    n >= 1e6 ? `R$ ${(n / 1e6).toLocaleString("pt-BR", { maximumFractionDigits: 1 })} mi`
      : n >= 1e3 ? `R$ ${(n / 1e3).toLocaleString("pt-BR", { maximumFractionDigits: 0 })} mil` : moeda.format(n),
  pct: (n: number) => `${Math.round(n)}%`,
  data: (iso: string) => iso.slice(0, 10).split("-").reverse().join("/"),
};
