"use client";

import { useState } from "react";
import type { Cenario, Status } from "@/lib/api";
import { fmt } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import { Chat } from "./Chat";
import { PlanoDoDia } from "./PlanoDoDia";
import { RelatorioTurno } from "./RelatorioTurno";

const ABAS = [
  { id: "plano", nome: "Plano do dia" },
  { id: "relatorio", nome: "Relatório do turno" },
  { id: "chat", nome: "Pergunte ao copiloto" },
] as const;
type Aba = (typeof ABAS)[number]["id"];

export function Painel() {
  const [aba, setAba] = useState<Aba>("plano");
  const [cenario, setCenario] = useState<Cenario>({ pessoas: 8, ritmo: 15, hora: "08:00" });
  const status = useApi<Status>("status", {}, 0);

  function teclado(e: React.KeyboardEvent, i: number) {
    const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (!d) return;
    const prox = ABAS[(i + d + ABAS.length) % ABAS.length];
    setAba(prox.id);
    document.getElementById(`aba-${prox.id}`)?.focus();
  }

  const s = status.dados;
  return (
    <>
      <header className="masthead">
        <div className="miolo">
          <div className="sobre">Centro de distribuição · operação do dia</div>
          <h1>Copiloto do CD</h1>
          <p className="lead">Quem separar primeiro, quantas pessoas faltam e o que contar à liderança.</p>
          <div className="estado" aria-live="polite">
            <span>Situação às<b>{cenario.hora}{s ? ` · ${fmt.data(s.data_referencia)}` : ""}</b></span>
            <span>Dados<b>{s ? (s.dados === "banco" ? "Banco da operação" : "Exemplo fictício") : "…"}</b></span>
            <span>IA<b>{s ? (s.ia ?? "Texto padrão") : "…"}</b></span>
          </div>
          <nav className="abas" role="tablist" aria-label="Telas do copiloto">
            {ABAS.map((a, i) => (
              <button
                key={a.id}
                id={`aba-${a.id}`}
                role="tab"
                aria-selected={aba === a.id}
                aria-controls={`painel-${a.id}`}
                tabIndex={aba === a.id ? 0 : -1}
                onClick={() => setAba(a.id)}
                onKeyDown={(e) => teclado(e, i)}
              >
                {a.nome}
              </button>
            ))}
          </nav>
        </div>
      </header>

      <main className="miolo">
        {status.erro && !s && (
          <div className="erro" role="alert">
            <strong>A API ainda não respondeu.</strong> {status.erro}{" "}
            <button className="botao contorno" onClick={status.tentar}>Tentar de novo</button>
          </div>
        )}
        <div id="painel-plano" role="tabpanel" aria-labelledby="aba-plano" hidden={aba !== "plano"}>
          {aba === "plano" && <PlanoDoDia cenario={cenario} mudar={setCenario} />}
        </div>
        <div id="painel-relatorio" role="tabpanel" aria-labelledby="aba-relatorio" hidden={aba !== "relatorio"}>
          {aba === "relatorio" && <RelatorioTurno />}
        </div>
        <div id="painel-chat" role="tabpanel" aria-labelledby="aba-chat" hidden={aba !== "chat"}>
          <Chat cenario={cenario} sugestoes={s?.perguntas_exemplo ?? []} temIA={!!s?.ia} />
        </div>
      </main>

      <footer className="rodape">
        <div className="miolo">
          Os números são calculados pelo sistema; a IA só redige o texto e recebe apenas totais agregados, nunca dados
          de pedidos ou de clientes. Dados de demonstração fictícios.
        </div>
      </footer>
    </>
  );
}
