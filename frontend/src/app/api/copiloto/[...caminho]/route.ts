/**
 * Ponte segura entre o navegador e a API (padrão "backend for frontend").
 *
 * - O navegador chama /api/copiloto/... neste mesmo site; quem chama a API do Render é o servidor do Vercel.
 * - O API_TOKEN fica só aqui (variável de ambiente do servidor). Não vai para o navegador nem para o código público.
 * - Só caminhos da lista abaixo passam: ninguém usa a ponte para alcançar outras rotas.
 * - Pedidos POST precisam vir deste mesmo site (proteção contra CSRF).
 * - Cada visitante recebe um identificador anônimo (cookie httpOnly) usado só no limite de uso da API.
 */
import { randomUUID } from "node:crypto";
import { cookies } from "next/headers";
import { NextRequest, NextResponse } from "next/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 60; // a API gratuita do Render pode levar ~50 s para "acordar"

const GET_PERMITIDOS = new Set([
  "status", "plano", "plano/resumo", "plano/simulacao", "plano/excel",
  "relatorio/turnos", "relatorio", "relatorio/texto", "relatorio/excel",
]);
const POST_PERMITIDOS = new Set(["perguntas"]);
const LIMITE_CORPO = 4_000; // bytes; uma pergunta tem no máximo 400 caracteres
const COOKIE = "cd_visitante";

type Ctx = { params: Promise<{ caminho: string[] }> };

function config() {
  const url = process.env.API_URL?.replace(/\/$/, "");
  const token = process.env.API_TOKEN;
  if (!url || !token) return null;
  return { url, token };
}

async function visitante(): Promise<{ id: string; novo: boolean }> {
  const atual = (await cookies()).get(COOKIE)?.value;
  if (atual && /^[0-9a-f-]{36}$/.test(atual)) return { id: atual, novo: false };
  return { id: randomUUID(), novo: true };
}

function erro(status: number, detail: string) {
  return NextResponse.json({ detail }, { status, headers: { "Cache-Control": "no-store" } });
}

async function repassar(req: NextRequest, ctx: Ctx, metodo: "GET" | "POST") {
  const cfg = config();
  if (!cfg) return erro(500, "O servidor do site ainda não foi configurado (API_URL / API_TOKEN).");

  const caminho = (await ctx.params).caminho.join("/");
  const permitidos = metodo === "GET" ? GET_PERMITIDOS : POST_PERMITIDOS;
  if (!permitidos.has(caminho)) return erro(404, "Não encontrado.");

  let corpo: string | undefined;
  if (metodo === "POST") {
    const origem = req.headers.get("origin");
    if (!origem || new URL(origem).host !== req.headers.get("host")) return erro(403, "Origem não permitida.");
    corpo = await req.text();
    if (corpo.length > LIMITE_CORPO) return erro(413, "Pergunta grande demais.");
  }

  const quem = await visitante();
  const destino = `${cfg.url}/api/${caminho}${req.nextUrl.search}`;
  let resposta: Response;
  try {
    resposta = await fetch(destino, {
      method: metodo,
      body: corpo,
      headers: {
        "x-api-token": cfg.token,
        "x-cliente-id": quem.id,
        ...(corpo ? { "content-type": "application/json" } : {}),
      },
      cache: "no-store",
      signal: AbortSignal.timeout(55_000),
    });
  } catch {
    return erro(504, "A API demorou para responder. Ela pode estar acordando; tente de novo em alguns segundos.");
  }

  const headers = new Headers({ "Cache-Control": "no-store" });
  for (const h of ["content-type", "content-disposition", "retry-after"]) {
    const v = resposta.headers.get(h);
    if (v) headers.set(h, v);
  }
  const saida = new NextResponse(resposta.body, { status: resposta.status, headers });
  if (quem.novo) {
    saida.cookies.set(COOKIE, quem.id, {
      httpOnly: true, secure: process.env.NODE_ENV === "production", sameSite: "lax", path: "/", maxAge: 60 * 60 * 24 * 30,
    });
  }
  return saida;
}

export function GET(req: NextRequest, ctx: Ctx) {
  return repassar(req, ctx, "GET");
}

export function POST(req: NextRequest, ctx: Ctx) {
  return repassar(req, ctx, "POST");
}
