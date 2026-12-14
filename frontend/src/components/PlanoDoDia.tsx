"use client";

import { useState } from "react";
import type { Cenario, EstadoPlanilha, Plano, Simulacao, Texto } from "@/lib/api";
import { fmt, urlExcel } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import { Planilha } from "./Planilha";
import { BotaoCopiar, Erro, Esqueleto, FaixaAgora, Kpi, Secao, RecadoTeo } from "./Comuns";

const limitar = (n: number, min: number, max: number) => Math.min(max, Math.max(min, Number.isFinite(n) ? n : min));

function Passo({ id, rotulo, valor, min, max, passo = 1, mudar, nota }: {
  id: string; rotulo: string; valor: number; min: number; max: number; passo?: number; mudar: (n: number) => void; nota: string;
}) {
  return (
    <div className="controle">
      <label className="sobre" htmlFor={id}>{rotulo}</label>
      <div className="passo">
        <button type="button" aria-label={`Diminuir ${rotulo.toLowerCase()}`} onClick={() => mudar(limitar(valor - passo, min, max))}>−</button>
        <input id={id} type="number" inputMode="numeric" min={min} max={max} step={passo} value={valor}
          onChange={(e) => mudar(limitar(Number(e.target.value), min, max))} />
        <button type="button" aria-label={`Aumentar ${rotulo.toLowerCase()}`} onClick={() => mudar(limitar(valor + passo, min, max))}>+</button>
      </div>
      <div className="nota">{nota}</div>
    </div>
  );
}

export function PlanoDoDia({ cenario, mudar, planilha, definirPlanilha, origemBase }: {
  cenario: Cenario; mudar: (c: Cenario) => void; planilha: EstadoPlanilha | null;
  definirPlanilha: (p: EstadoPlanilha | null) => void; origemBase?: string;
}) {
  const fonte = { ...cenario, planilha: planilha?.id };
  const [soRisco, setSoRisco] = useState(false);
  const [ajuste, setAjuste] = useState(0);
  const [ritmoSim, setRitmoSim] = useState<number | null>(null);

  const plano = useApi<Plano>("plano", { ...fonte, so_risco: soRisco, limite: 60 });
  const resumo = useApi<Texto>("plano/resumo", fonte, 700);
  const mudouSimulacao = ajuste !== 0 || (ritmoSim !== null && ritmoSim !== cenario.ritmo);
  const sim = useApi<Simulacao>(mudouSimulacao ? "plano/simulacao" : null,
    { ...fonte, ajuste, ritmo_simulado: ritmoSim ?? cenario.ritmo });

  const p = plano.dados;
  const ind = p?.indicadores;
  const maxFila = Math.max(1, ...(p?.por_corte.map((c) => c.pedidos_na_fila) ?? [1]));

  return (
    <>
      <Planilha ativa={planilha} definir={definirPlanilha} origemBase={origemBase} />
      <div className="controles" role="group" aria-label="Cenário do turno">
        <Passo id="pessoas" rotulo="Pessoas na separação" valor={cenario.pessoas} min={0} max={500}
          mudar={(n) => mudar({ ...cenario, pessoas: n })} nota="Quem está separando agora" />
        <Passo id="ritmo" rotulo="Ritmo por pessoa" valor={cenario.ritmo} min={1} max={500}
          mudar={(n) => mudar({ ...cenario, ritmo: n })} nota="Pedidos por pessoa por hora" />
        <div className="controle">
          <label className="sobre" htmlFor="hora">Hora de referência</label>
          <div className="passo">
            <input id="hora" type="time" step={900} value={cenario.hora} style={{ width: "100%", textAlign: "left" }}
              onChange={(e) => e.target.value && mudar({ ...cenario, hora: e.target.value })} />
          </div>
          <div className="nota">O plano é calculado para este horário</div>
        </div>
      </div>

      {plano.erro && <Erro mensagem={plano.erro} tentar={plano.tentar} />}
      {!p && !plano.erro && <Esqueleto altura="9rem" />}

      {p && ind && (
        <div aria-busy={plano.carregando} style={{ opacity: plano.carregando ? 0.6 : 1, transition: "opacity .2s" }}>
          <FaixaAgora d={p.decisao} />

          <div className="kpis">
            <Kpi rotulo="Na fila de separação" valor={fmt.int(ind.pendentes_na_fila_separacao)}
              nota={`${fmt.int(ind.total_pendentes)} pendentes no total`} />
            <Kpi rotulo="Em risco de perder o corte" valor={fmt.int(ind.pedidos_em_risco)}
              tom={ind.pedidos_em_risco > 0 ? "risco" : "prazo"}
              nota={ind.pendentes_na_fila_separacao
                ? `${fmt.pct((ind.pedidos_em_risco / ind.pendentes_na_fila_separacao) * 100)} da fila de separação`
                : "Fila vazia"} />
            <Kpi rotulo="Valor em risco" valor={fmt.moedaCurta(ind.valor_em_risco)} tom={ind.valor_em_risco > 0 ? "risco" : undefined}
              nota={fmt.moeda(ind.valor_em_risco)} />
            <Kpi rotulo="Pessoas necessárias" valor={ind.pessoas_necessarias_sem_risco === null ? "—" : fmt.int(ind.pessoas_necessarias_sem_risco)}
              nota={`Hoje: ${ind.pessoas_separacao} · capacidade ${fmt.int(ind.capacidade_por_hora)} pedidos/h`} />
          </div>

          <div className="duas-colunas">
            <Secao titulo="Resumo para a liderança"
              acoes={resumo.dados && <BotaoCopiar texto={resumo.dados.texto} />}>
              {resumo.erro && <Erro mensagem={resumo.erro} tentar={resumo.tentar} />}
              <RecadoTeo {...resumo.dados} carregando={resumo.carregando} quando={`plano das ${cenario.hora}`} />
              <div className="acoes">
                <a className="botao" href={urlExcel("plano/excel", fonte)} download>Baixar plano em Excel</a>
              </div>
            </Secao>

            <Secao titulo="E se mudar a equipe?">
              <div className="simulador">
                <div className="linha">
                  <div>
                    <label className="sobre" htmlFor="ajuste">Pessoas a mais ou a menos: <b>{ajuste > 0 ? `+${ajuste}` : ajuste}</b></label>
                    <input id="ajuste" type="range" min={-5} max={10} value={ajuste} onChange={(e) => setAjuste(Number(e.target.value))} />
                  </div>
                  <div>
                    <label className="sobre" htmlFor="ritmo-sim">Ritmo simulado: <b>{ritmoSim ?? cenario.ritmo}</b>/h</label>
                    <input id="ritmo-sim" type="range" min={5} max={40} value={ritmoSim ?? cenario.ritmo}
                      onChange={(e) => setRitmoSim(Number(e.target.value))} />
                  </div>
                </div>
                <p className="frase" aria-live="polite">
                  {!mudouSimulacao ? "Mova os controles para ver quantos pedidos em risco mudam."
                    : sim.dados ? sim.dados.frase : sim.erro ?? "Calculando…"}
                </p>
                {mudouSimulacao && (
                  <div className="acoes">
                    <button className="botao contorno" onClick={() => { setAjuste(0); setRitmoSim(null); }}>Limpar cenário</button>
                    {sim.dados && (
                      <button className="botao" onClick={() => mudar({ ...cenario, pessoas: sim.dados!.pessoas_depois, ritmo: sim.dados!.ritmo_depois })}>
                        Usar este cenário
                      </button>
                    )}
                  </div>
                )}
              </div>
            </Secao>
          </div>

          <Secao titulo="Risco por transportadora">
            <div className="barras">
              {p.por_corte.map((c) => {
                const largura = (c.pedidos_na_fila / maxFila) * 100;
                const risco = c.pedidos_na_fila ? (c.em_risco / c.pedidos_na_fila) * largura : 0;
                return (
                  <div className="barra-linha" key={`${c.horario_corte}-${c.transportadora}`}>
                    <div className="rotulo"><b>{c.horario_corte}</b>{c.transportadora}</div>
                    <div className="trilho" role="img"
                      aria-label={`${c.transportadora}, corte ${c.horario_corte}: ${c.pedidos_na_fila} na fila, ${c.em_risco} em risco`}>
                      <div className="cheio" style={{ width: `${largura}%` }} />
                      <div className="risco" style={{ left: `${largura - risco}%`, width: `${risco}%` }} />
                    </div>
                    <div className="numero">
                      {c.corte_encerrado ? "Encerrado" : c.em_risco ? <span style={{ color: "var(--risco)" }}>{fmt.int(c.em_risco)} em risco</span> : <span style={{ color: "var(--prazo)" }}>No prazo</span>}
                      <small>{fmt.int(c.pedidos_na_fila)} na fila</small>
                    </div>
                  </div>
                );
              })}
            </div>
            <div className="legenda">
              <span><i style={{ background: "var(--tinta)" }} />Na fila, sai no prazo</span>
              <span><i style={{ background: "var(--risco)" }} />Em risco de perder o corte</span>
            </div>
          </Secao>

          <Secao titulo="Ordem de separação"
            acoes={
              <label className="filtro">
                <input type="checkbox" checked={soRisco} onChange={(e) => setSoRisco(e.target.checked)} />
                Só pedidos em risco
              </label>
            }>
            <div className="tabela-rolagem" style={{ maxHeight: 520 }}>
              <table>
                <caption className="so-leitor">Fila de separação em ordem de prioridade</caption>
                <thead>
                  <tr>
                    <th className="num">#</th><th>Pedido</th><th>Corte</th><th>Transportadora</th><th>Marca</th>
                    <th>Canal</th><th>Prazo</th><th className="num">Itens</th><th className="num">Valor</th><th>Situação</th>
                  </tr>
                </thead>
                <tbody>
                  {p.fila.itens.map((f) => (
                    <tr key={f.pedido_id}>
                      <td className="num">{f.posicao}</td><td>{f.pedido_id}</td><td>{f.horario_corte}</td>
                      <td>{f.transportadora}</td><td>{f.marca}</td><td>{f.canal}</td><td>{fmt.data(f.prazo_prometido)}</td>
                      <td className="num">{fmt.int(f.qtd_itens)}</td><td className="num">{fmt.moeda(f.valor_total)}</td>
                      <td>{f.em_risco ? <span className="selo risco">Em risco</span> : <span className="selo prazo">No prazo</span>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="origem">
              Primeiros {fmt.int(p.fila.itens.length)} de {fmt.int(p.fila.total)} pedidos. A lista completa está no Excel.
            </div>
          </Secao>
        </div>
      )}
    </>
  );
}
