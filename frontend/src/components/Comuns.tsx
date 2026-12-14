"use client";

import { useState } from "react";
import type { Decisao } from "@/lib/api";

export function Secao({ sobre, titulo, acoes, children }: {
  sobre: string; titulo: string; acoes?: React.ReactNode; children: React.ReactNode;
}) {
  return (
    <section className="secao" aria-label={titulo}>
      <header>
        <div>
          <div className="sobre">{sobre}</div>
          <h2>{titulo}</h2>
        </div>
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

export function TextoIA({ texto, origem, aviso, carregando }: {
  texto?: string; origem?: string; aviso?: string | null; carregando: boolean;
}) {
  if (carregando && !texto) return <Esqueleto altura="9rem" />;
  if (!texto) return null;
  return (
    <div aria-busy={carregando}>
      <div className="texto-ia">{texto}</div>
      <div className="origem">
        {origem === "template" ? "Texto padrão, montado direto dos números" : `Redigido por ${origem}`} · números
        calculados pelo sistema, não pela IA
      </div>
      {aviso && <div className="aviso">{aviso}</div>}
    </div>
  );
}
