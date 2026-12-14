/**
 * Ponte segura entre o navegador e a API (padrão "backend for frontend").
 *
 * - O navegador chama /api/copiloto/... neste mesmo site; quem chama a API do Render é o servidor do Vercel.
 * - O API_TOKEN fica só aqui (variável de ambiente do servidor). Não vai para o navegador nem para o código público.
 * - Só caminhos da lista abaixo passam: ninguém usa a ponte para alcançar outras rotas.
 * - POST e DELETE precisam vir deste mesmo site (proteção contra CSRF).
 * - A planilha do gestor passa direto para a API (até 4 MB), sem ser gravada aqui.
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
const ID = "[A-Za-z0-9_-]{16,64}";
const PERMITIDOS: Record<Metodo, RegExp[]> = {
  GET: [new RegExp(`^planilhas/${ID}$`)],
  POST: [/^perguntas$/, /^planilhas$/, new RegExp(`^planilhas/${ID}/ajustes$`)],
  DELETE: [new RegExp(`^planilhas/${ID}$`)],
};
const LIMITE_JSON = 16_000; // bytes; pergunta (400 caracteres) ou ajustes da planilha
const LIMITE_ARQUIVO = 4 * 1024 * 1024;

type Metodo = "GET" | "POST" | "DELETE";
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

function permitido(metodo: Metodo, caminho: string) {
  return (metodo === "GET" && GET_PERMITIDOS.has(caminho)) || PERMITIDOS[metodo].some((r) => r.test(caminho));
}

async function repassar(req: NextRequest, ctx: Ctx, metodo: Metodo) {
  const cfg = config();
  if (!cfg) return erro(500, "O servidor do site ainda não foi configurado (API_URL / API_TOKEN).");

  const caminho = (await ctx.params).caminho.join("/");
  if (!permitido(metodo, caminho)) return erro(404, "Não encontrado.");

  const arquivo = metodo === "POST" && caminho === "planilhas";
  let corpo: ArrayBuffer | string | undefined;
  if (metodo !== "GET") {
    const origem = req.headers.get("origin");
    if (!origem || new URL(origem).host !== req.headers.get("host")) return erro(403, "Origem não permitida.");
    const limite = arquivo ? LIMITE_ARQUIVO : LIMITE_JSON;
    if (Number(req.headers.get("content-length") ?? 0) > limite) return erro(413, "Arquivo grande demais (até 4 MB).");
    if (metodo === "POST") {
      corpo = arquivo ? await req.arrayBuffer() : await req.text();
      const tamanho = typeof corpo === "string" ? corpo.length : corpo.byteLength;
      if (tamanho > limite) return erro(413, "Arquivo grande demais (até 4 MB).");
    }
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
        ...(corpo !== undefined
          ? { "content-type": arquivo ? "application/octet-stream" : "application/json" }
          : {}),
        ...(arquivo ? { "x-arquivo-nome": (req.headers.get("x-arquivo-nome") ?? "planilha").slice(0, 200) } : {}),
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
  const saida = new NextResponse(resposta.status === 204 ? null : resposta.body, { status: resposta.status, headers });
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

export function DELETE(req: NextRequest, ctx: Ctx) {
  return repassar(req, ctx, "DELETE");
}
