"use client";

import { useEffect, useRef, useState } from "react";
import type { Cenario } from "@/lib/api";
import { ErroApi, perguntar } from "@/lib/api";

type Mensagem =
  | { de: "usuario"; texto: string }
  | { de: "ia"; texto: string; origem?: string; aviso?: string | null; erro?: boolean };

const NOMES_CONSULTA: Record<string, string> = {
  resumo_geral: "totais do dia",
  risco_por_marca: "risco por marca",
  risco_por_transportadora: "risco por transportadora",
  risco_por_canal: "risco por canal",
  produtividade_turno: "produtividade do turno",
};
const LIMITE = 400;

export function Chat({ cenario, sugestoes, temIA }: { cenario: Cenario; sugestoes: string[]; temIA: boolean }) {
  const [msgs, setMsgs] = useState<Mensagem[]>([]);
  const [texto, setTexto] = useState("");
  const [pensando, setPensando] = useState(false);
  const fim = useRef<HTMLDivElement>(null);
  const campo = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    fim.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [msgs, pensando]);

  async function enviar(pergunta: string) {
    const p = pergunta.trim();
    if (p.length < 2 || pensando) return;
    setMsgs((m) => [...m, { de: "usuario", texto: p }]);
    setTexto("");
    setPensando(true);
    try {
      const r = await perguntar({ ...cenario, pergunta: p });
      const consultas = r.consultas.map((c) => NOMES_CONSULTA[c] ?? c.replaceAll("_", " "));
      const origem = `${consultas.length ? `Consultou: ${consultas.join(", ")} · ` : ""}${r.ia}`;
      setMsgs((m) => [...m, { de: "ia", texto: r.texto, origem, aviso: r.aviso }]);
    } catch (e) {
      const msg = e instanceof ErroApi ? e.message : "Sem conexão com o servidor. Tente de novo.";
      setMsgs((m) => [...m, { de: "ia", texto: msg, erro: true }]);
    } finally {
      setPensando(false);
      campo.current?.focus();
    }
  }

  return (
    <div className="chat">
      <div className="chat-topo">
        <div className="sobre">Pergunte ao copiloto · cenário das {cenario.hora} com {cenario.pessoas} pessoas</div>
        {msgs.length > 0 && (
          <button className="botao contorno" onClick={() => setMsgs([])} disabled={pensando}>Nova conversa</button>
        )}
      </div>

      {msgs.length === 0 ? (
        <div className="boas-vindas">
          <div className="sobre">Dados do dia, em linguagem simples</div>
          <h2>O que você quer saber?</h2>
          <p>
            A IA consulta só os totais calculados pelo sistema (risco por transportadora, marca, corte, produtividade).
            Ela não vê pedidos individuais nem dados de clientes, e não inventa números.
          </p>
          {!temIA && <div className="aviso" style={{ display: "inline-block", marginTop: "1rem" }}>O chat precisa de uma IA configurada no servidor.</div>}
          <div className="sugestoes">
            {sugestoes.map((s) => (
              <button key={s} onClick={() => enviar(s)} disabled={pensando}>{s}</button>
            ))}
          </div>
        </div>
      ) : (
        <div className="mensagens" aria-live="polite">
          {msgs.map((m, i) =>
            m.de === "usuario" ? (
              <div className="msg usuario" key={i}><div className="balao">{m.texto}</div></div>
            ) : (
              <div className="msg ia" key={i}>
                <div className="avatar" aria-hidden="true">C</div>
                <div className="balao">
                  <span className="so-leitor">Copiloto: </span>
                  {m.erro ? <div className="erro" style={{ margin: 0 }}>{m.texto}</div> : m.texto}
                  {m.origem && <div className="origem">{m.origem}</div>}
                  {m.aviso && <div className="aviso">{m.aviso}</div>}
                </div>
              </div>
            ),
          )}
          {pensando && (
            <div className="msg ia">
              <div className="avatar" aria-hidden="true">C</div>
              <div className="balao digitando" aria-label="O copiloto está consultando os dados"><span /><span /><span /></div>
            </div>
          )}
        </div>
      )}
      <div ref={fim} />

      <div className="entrada">
        <form onSubmit={(e) => { e.preventDefault(); enviar(texto); }}>
          <label htmlFor="pergunta" className="so-leitor">Sua pergunta</label>
          <textarea id="pergunta" ref={campo} rows={1} maxLength={LIMITE} value={texto} placeholder="Pergunte sobre os dados do dia…"
            onChange={(e) => setTexto(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                enviar(texto);
              }
            }} />
          <button className="enviar" type="submit" disabled={pensando || texto.trim().length < 2} aria-label="Enviar pergunta">↑</button>
        </form>
        <div className="rodape-chat">
          Cada pergunta é respondida a partir dos dados do dia, sem memória da conversa. {texto.length > LIMITE - 60 && `${texto.length}/${LIMITE}`}
        </div>
      </div>
    </div>
  );
}
