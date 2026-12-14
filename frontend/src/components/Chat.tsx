"use client";

import { useEffect, useRef, useState } from "react";
import type { Cenario, EstadoPlanilha } from "@/lib/api";
import { ErroApi, perguntar } from "@/lib/api";
import { Rosto } from "./Comuns";

type Mensagem =
  | { de: "usuario"; texto: string }
  | { de: "teo"; texto: string; olhou?: string; aviso?: string | null; erro?: boolean };

// O que o Téo consultou, dito do jeito dele.
const ONDE_OLHOU: Record<string, string> = {
  resumo_geral: "os totais do dia",
  risco_por_marca: "o risco por marca",
  risco_por_transportadora: "os cortes das transportadoras",
  risco_por_canal: "o risco por canal",
  produtividade_turno: "a produtividade do turno",
};
const LIMITE = 400;

export function Chat({ cenario, sugestoes, temIA, planilha }: {
  cenario: Cenario; sugestoes: string[]; temIA: boolean; planilha: EstadoPlanilha | null;
}) {
  const [msgs, setMsgs] = useState<Mensagem[]>([]);
  const [texto, setTexto] = useState("");
  const [pensando, setPensando] = useState(false);
  const fim = useRef<HTMLDivElement>(null);
  const campo = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (msgs.length) fim.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [msgs, pensando]);

  async function enviar(pergunta: string) {
    const p = pergunta.trim();
    if (p.length < 2 || pensando) return;
    setMsgs((m) => [...m, { de: "usuario", texto: p }]);
    setTexto("");
    setPensando(true);
    try {
      const r = await perguntar({ ...cenario, pergunta: p, planilha: planilha?.id });
      const lugares = r.consultas.map((c) => ONDE_OLHOU[c]).filter(Boolean);
      const olhou = lugares.length ? `Olhei ${lugares.join(" e ")}.` : undefined;
      setMsgs((m) => [...m, { de: "teo", texto: r.texto, olhou, aviso: r.aviso }]);
    } catch (e) {
      const msg = e instanceof ErroApi ? e.message : "Fiquei sem sinal aqui. Tenta de novo?";
      setMsgs((m) => [...m, { de: "teo", texto: msg, erro: true }]);
    } finally {
      setPensando(false);
      campo.current?.focus();
    }
  }

  return (
    <div className="chat">
      <div className="chat-topo">
        <span className="cenario-chat">
          Conversa sobre o plano das {cenario.hora}, com {cenario.pessoas} pessoas na separação
          {planilha ? ` · planilha ${planilha.arquivo}` : ""}
        </span>
        {msgs.length > 0 && (
          <button className="botao contorno" onClick={() => setMsgs([])} disabled={pensando}>Nova conversa</button>
        )}
      </div>

      {msgs.length === 0 ? (
        <div className="ola">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/teo.webp" alt="Téo, o copiloto do CD, com o leitor de código de barras na mão" width={168} height={168} />
          <div>
            <h2>Oi, eu sou o Téo.</h2>
            <p>
              {temIA
                ? "Cuido da fila com você. Pergunta sobre os cortes, as transportadoras, as marcas ou o último turno."
                : "Estou fora do ar agora. As outras telas continuam funcionando normalmente."}
            </p>
            {temIA && (
              <div className="atalhos">
                {sugestoes.map((s) => (
                  <button key={s} onClick={() => enviar(s)} disabled={pensando}>{s}</button>
                ))}
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="mensagens" aria-live="polite">
          {msgs.map((m, i) =>
            m.de === "usuario" ? (
              <div className="msg usuario" key={i}><div className="balao">{m.texto}</div></div>
            ) : (
              <div className="msg ia" key={i}>
                <Rosto tamanho={34} />
                <div className="balao">
                  <span className="so-leitor">Téo: </span>
                  {m.erro ? <div className="erro" style={{ margin: 0 }}>{m.texto}</div> : m.texto}
                  {m.olhou && <div className="origem">{m.olhou}</div>}
                  {m.aviso && <div className="aviso">{m.aviso}</div>}
                </div>
              </div>
            ),
          )}
          {pensando && (
            <div className="msg ia">
              <Rosto tamanho={34} />
              <div className="balao digitando" aria-label="O Téo está olhando os números"><span /><span /><span /></div>
            </div>
          )}
        </div>
      )}
      <div ref={fim} />

      <div className="entrada">
        <form onSubmit={(e) => { e.preventDefault(); enviar(texto); }}>
          <label htmlFor="pergunta" className="so-leitor">Sua pergunta para o Téo</label>
          <textarea id="pergunta" ref={campo} rows={1} maxLength={LIMITE} value={texto} placeholder="Escreva para o Téo…"
            disabled={!temIA}
            onChange={(e) => setTexto(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                enviar(texto);
              }
            }} />
          <button className="enviar" type="submit" disabled={pensando || texto.trim().length < 2} aria-label="Enviar">↑</button>
        </form>
        {texto.length > LIMITE - 60 && <div className="rodape-chat">{texto.length}/{LIMITE}</div>}
      </div>
    </div>
  );
}
