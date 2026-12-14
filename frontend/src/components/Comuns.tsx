"use client";

import { useState } from "react";
import type { Decisao } from "@/lib/api";

export function Secao({ titulo, acoes, children }: { titulo: string; acoes?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="secao" aria-label={titulo}>
      <header>
        <h2>{titulo}</h2>
        {acoes}
      </header>
      {children}
    </section>
  );
}

export function FaixaAgora({ d }: { d: Decisao }) {
  return (
    <div className="agora" data-tom={d.tom} role="status">
      <div className="sobre">{d.rotulo}</div>
      <h2>{d.titulo}</h2>
      <p>{d.detalhe}</p>
    </div>
  );
}

export function Kpi({ rotulo, valor, nota, tom }: { rotulo: string; valor: string; nota?: string; tom?: "risco" | "prazo" }) {
  return (
    <div className="kpi" data-tom={tom}>
      <div className="sobre">{rotulo}</div>
      <span className="valor">{valor}</span>
      {nota && <div className="nota">{nota}</div>}
    </div>
  );
}

export function Erro({ mensagem, tentar }: { mensagem: string; tentar?: () => void }) {
  return (
    <div className="erro" role="alert">
      <strong>Não deu certo agora.</strong> {mensagem}
      {tentar && (
        <div>
          <button className="botao contorno" onClick={tentar}>Tentar de novo</button>
        </div>
      )}
    </div>
  );
}

export function Esqueleto({ altura = "6rem" }: { altura?: string }) {
  return <div className="esqueleto" style={{ minHeight: altura }} aria-hidden="true" />;
}

export function BotaoCopiar({ texto }: { texto: string }) {
  const [ok, setOk] = useState(false);
  return (
    <button
      className="botao contorno"
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(texto);
          setOk(true);
          setTimeout(() => setOk(false), 2000);
        } catch {
          setOk(false);
        }
      }}
    >
      <span aria-live="polite">{ok ? "Copiado" : "Copiar texto"}</span>
    </button>
  );
}

export function Rosto({ tamanho = 36 }: { tamanho?: number }) {
  // eslint-disable-next-line @next/next/no-img-element
  return <img className="rosto" src="/teo-rosto.webp" alt="" width={tamanho} height={tamanho} style={{ width: tamanho, height: tamanho }} />;
}

/** Texto escrito pelo Téo (o agente). O aviso aparece só quando a IA não respondeu e entrou o texto padrão. */
export function RecadoTeo({ texto, aviso, carregando, quando }: {
  texto?: string; aviso?: string | null; carregando: boolean; quando?: string;
}) {
  if (carregando && !texto) {
    return (
      <div className="recado">
        <div className="recado-quem"><Rosto /><span><b>Téo</b> está conferindo os números…</span></div>
        <Esqueleto altura="6rem" />
      </div>
    );
  }
  if (!texto) return null;
  return (
    <div className="recado" aria-busy={carregando}>
      <div className="recado-quem"><Rosto /><span><b>Téo</b>{quando ? ` · ${quando}` : ""}</span></div>
      <p>{texto}</p>
      {aviso && <div className="aviso">{aviso}</div>}
    </div>
  );
}
