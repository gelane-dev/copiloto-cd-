"use client";

import { useEffect, useState } from "react";
import type { Relatorio, Texto, Turno } from "@/lib/api";
import { fmt, urlExcel } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import { BotaoCopiar, Erro, Esqueleto, FaixaAgora, Kpi, Secao, TextoIA } from "./Comuns";

export function RelatorioTurno() {
  const turnos = useApi<Turno[]>("relatorio/turnos", {}, 0);
  const [escolha, setEscolha] = useState<Turno | null>(null);
  useEffect(() => {
    if (!escolha && turnos.dados?.length) setEscolha(turnos.dados[0]);
  }, [turnos.dados, escolha]);

  const params = escolha ? { data: escolha.data, turno: escolha.turno } : {};
  const rel = useApi<Relatorio>(escolha ? "relatorio" : null, params, 0);
  const texto = useApi<Texto>(escolha ? "relatorio/texto" : null, params, 300);

  const r = rel.dados;
  const ind = r?.indicadores;
  const piorHora = r ? Math.min(...r.por_hora.map((h) => h.pct_meta)) : 0;
  const escalaMax = r ? Math.max(110, ...r.por_hora.map((h) => h.pct_meta)) : 110;

  return (
    <>
      <div className="controles" style={{ gridTemplateColumns: "minmax(0, 1fr)" }}>
        <div className="controle">
          <label className="sobre" htmlFor="turno">Turno</label>
          <select id="turno" style={{ marginTop: "0.35rem", maxWidth: "24rem" }}
            value={escolha ? `${escolha.data}|${escolha.turno}` : ""}
            onChange={(e) => setEscolha(turnos.dados?.find((t) => `${t.data}|${t.turno}` === e.target.value) ?? null)}>
            {turnos.dados?.map((t) => <option key={`${t.data}|${t.turno}`} value={`${t.data}|${t.turno}`}>{t.nome}</option>)}
          </select>
          <div className="nota">Produtividade hora a hora de separação, conferência e expedição</div>
        </div>
      </div>

      {(turnos.erro || rel.erro) && <Erro mensagem={(turnos.erro || rel.erro)!} tentar={turnos.erro ? turnos.tentar : rel.tentar} />}
      {!r && !rel.erro && !turnos.erro && <Esqueleto altura="9rem" />}

      {r && ind && (
        <div aria-busy={rel.carregando} style={{ opacity: rel.carregando ? 0.6 : 1 }}>
          <FaixaAgora d={r.decisao} />

          <div className="kpis">
            <Kpi rotulo="Volumes no turno" valor={fmt.int(ind.total_volumes)} nota={`Meta ${fmt.int(ind.meta_total)}`} />
            <Kpi rotulo="Da meta atingida" valor={fmt.pct(ind.pct_geral)} tom={ind.pct_geral >= 100 ? "prazo" : ind.pct_geral < 90 ? "risco" : undefined}
              nota={`${ind.turno_nome} · ${ind.hora_inicio} às ${ind.hora_fim}`} />
            <Kpi rotulo="Etapa mais lenta" valor={ind.etapa_mais_lenta_nome} nota={`${fmt.pct(ind.pct_etapa_mais_lenta)} da meta`} />
            <Kpi rotulo="Pior hora" valor={ind.pior_hora} nota={`${fmt.pct(ind.pct_pior_hora)} da meta`} />
          </div>

          <div className="duas-colunas">
            <Secao sobre="Para enviar" titulo="Relatório pronto para o WhatsApp"
              acoes={texto.dados && <BotaoCopiar texto={texto.dados.texto} />}>
              {texto.erro && <Erro mensagem={texto.erro} tentar={texto.tentar} />}
              <TextoIA {...texto.dados} carregando={texto.carregando} />
              <div className="acoes">
                <a className="botao" href={urlExcel("relatorio/excel", params)} download>Baixar Excel do turno</a>
              </div>
            </Secao>

            <Secao sobre="Etapas" titulo="Resultado contra a meta">
              <div className="barras">
                {r.por_etapa.map((e) => {
                  const escala = Math.max(110, e.pct_meta);
                  return (
                    <div className="barra-linha" key={e.etapa}>
                      <div className="rotulo"><b>{e.etapa_nome}</b>{e.pessoas_media} pessoas</div>
                      <div className="trilho" role="img" aria-label={`${e.etapa_nome}: ${fmt.pct(e.pct_meta)} da meta`}>
                        <div className="cheio" style={{ width: `${(e.pct_meta / escala) * 100}%`,
                          background: e.pct_meta >= 100 ? "var(--prazo)" : e.pct_meta < 90 ? "var(--risco)" : "var(--tinta)" }} />
                        <div className="meta" style={{ left: `${(100 / escala) * 100}%` }} />
                      </div>
                      <div className="numero">{fmt.pct(e.pct_meta)}<small>{fmt.int(e.volumes)} de {fmt.int(e.meta)}</small></div>
                    </div>
                  );
                })}
              </div>
              <div className="legenda">
                <span><i style={{ background: "var(--prazo)" }} />Na meta</span>
                <span><i style={{ background: "var(--tinta)" }} />Entre 90% e 100%</span>
                <span><i style={{ background: "var(--risco)" }} />Abaixo de 90%</span>
                <span>Traço vertical = meta</span>
              </div>
            </Secao>
          </div>

          <Secao sobre="Ritmo" titulo="Hora a hora, % da meta">
            <div className="colunas" role="img"
              aria-label={`Percentual da meta por hora: ${r.por_hora.map((h) => `${h.hora_fmt} ${fmt.pct(h.pct_meta)}`).join(", ")}`}>
              <div className="linha-meta" style={{ bottom: `${(100 / escalaMax) * 100}%` }}><span>meta 100%</span></div>
              {r.por_hora.map((h) => (
                <div key={h.hora_fmt} className="coluna" data-abaixo={h.pct_meta < 100} data-pior={h.pct_meta === piorHora}
                  style={{ height: `${(h.pct_meta / escalaMax) * 100}%` }}>
                  <span>{fmt.pct(h.pct_meta)}</span>
                </div>
              ))}
            </div>
            <div className="horas" aria-hidden="true">{r.por_hora.map((h) => <span key={h.hora_fmt}>{h.hora_fmt}</span>)}</div>
            <div className="legenda">
              <span><i style={{ background: "var(--tinta)" }} />Na meta</span>
              <span><i style={{ background: "var(--tinta-3)" }} />Abaixo da meta</span>
              <span><i style={{ background: "var(--risco)" }} />Pior hora do turno</span>
            </div>
          </Secao>
        </div>
      )}
    </>
  );
}
