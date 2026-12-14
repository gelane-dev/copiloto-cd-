"use client";

import { useState } from "react";
import type { Cenario, EstadoPlanilha, Status } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import { Chat } from "./Chat";
import { PlanoDoDia } from "./PlanoDoDia";
import { RelatorioTurno } from "./RelatorioTurno";

function diaSemana(iso: string) {
  const d = new Date(`${iso}T12:00:00`);
  return d.toLocaleDateString("pt-BR", { weekday: "short", day: "numeric", month: "short" }).replace(/\./g, "");
}

const ABAS = [
  { id: "plano", nome: "Plano do dia" },
  { id: "relatorio", nome: "Relatório do turno" },
  { id: "chat", nome: "Fale com o Téo" },
] as const;
type Aba = (typeof ABAS)[number]["id"];

export function Painel() {
  const [aba, setAba] = useState<Aba>("plano");
  const [cenario, setCenario] = useState<Cenario>({ pessoas: 8, ritmo: 15, hora: "08:00" });
  const [planilha, setPlanilha] = useState<EstadoPlanilha | null>(null);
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
      <header className="topo">
        <div className="miolo">
          <span className="marca">Copiloto do CD</span>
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
          <span className="quando" aria-live="polite">
            {s ? <>{diaSemana(planilha?.data_referencia ?? s.data_referencia)} · </> : null}<b>{cenario.hora}</b>
          </span>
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
          {aba === "plano" && (
            <PlanoDoDia key={planilha?.id ?? "base"} cenario={cenario} mudar={setCenario} planilha={planilha}
              definirPlanilha={setPlanilha}
              origemBase={s?.dados} />
          )}
        </div>
        <div id="painel-relatorio" role="tabpanel" aria-labelledby="aba-relatorio" hidden={aba !== "relatorio"}>
          {aba === "relatorio" && <RelatorioTurno />}
        </div>
        <div id="painel-chat" role="tabpanel" aria-labelledby="aba-chat" hidden={aba !== "chat"}>
          <Chat key={planilha?.id ?? "base"} cenario={cenario} sugestoes={s?.perguntas_exemplo ?? []} temIA={s ? !!s.ia : true} planilha={planilha} />
        </div>
      </main>

      <footer className="rodape">
        <div className="miolo">
          Copiloto do CD · {s?.dados === "banco" ? "dados da operação" : "dados de demonstração"}
        </div>
      </footer>
    </>
  );
}
