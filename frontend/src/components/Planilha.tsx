"use client";

import { useEffect, useRef, useState } from "react";
import type { EstadoPlanilha } from "@/lib/api";
import { ErroApi, ajustarPlanilha, enviarPlanilha, fmt, removerPlanilha, verPlanilha } from "@/lib/api";
import { Rosto } from "./Comuns";

const FORMATOS = ".csv,.txt,.tsv,.xlsx,.xlsm,.xls,.ods,.json";
const GUARDA = "cd_planilha";

/** Barra "de onde vêm os dados" + envio e revisão da planilha do gestor. */
export function Planilha({ ativa, definir, origemBase }: {
  ativa: EstadoPlanilha | null; definir: (p: EstadoPlanilha | null) => void; origemBase?: string;
}) {
  const [revisando, setRevisando] = useState<EstadoPlanilha | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [arrastando, setArrastando] = useState(false);
  const entrada = useRef<HTMLInputElement>(null);

  // Ao recarregar a página, retoma a planilha da sessão (se ainda não expirou).
  useEffect(() => {
    const id = sessionStorage.getItem(GUARDA);
    if (!id || ativa) return;
    verPlanilha(id).then((p) => (p.pronta ? definir(p) : setRevisando(p))).catch(() => sessionStorage.removeItem(GUARDA));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function executar(acao: () => Promise<EstadoPlanilha>) {
    setOcupado(true);
    setErro(null);
    try {
      const p = await acao();
      sessionStorage.setItem(GUARDA, p.id);
      setRevisando(p);
    } catch (e) {
      setErro(e instanceof ErroApi ? e.message : "Não consegui enviar. Confira a conexão e tente de novo.");
    } finally {
      setOcupado(false);
    }
  }

  function escolher(arquivos: FileList | null) {
    const arquivo = arquivos?.[0];
    if (!arquivo) return;
    if (arquivo.size > 4 * 1024 * 1024) {
      setErro("O arquivo passa de 4 MB. Envie só os pedidos do dia.");
      return;
    }
    executar(() => enviarPlanilha(arquivo));
  }

  async function descartar() {
    const id = revisando?.id ?? ativa?.id;
    setRevisando(null);
    definir(null);
    sessionStorage.removeItem(GUARDA);
    if (id) await removerPlanilha(id).catch(() => undefined);
  }

  const seletor = (
    <input ref={entrada} type="file" accept={FORMATOS} hidden
      onChange={(e) => { escolher(e.target.files); e.target.value = ""; }} />
  );

  if (revisando) {
    const p = revisando;
    const usadas = new Set(p.campos.map((c) => c.coluna).filter(Boolean));
    return (
      <section className="revisao" aria-label="Revisão da planilha">
        <div className="recado-quem"><Rosto /><span><b>Téo</b> organizou sua planilha. Confere se as colunas estão certas?</span></div>
        <p className="revisao-resumo">
          <b>{p.arquivo}</b>{p.aba ? ` · aba ${p.aba}` : ""} · {fmt.int(p.linhas_lidas)} linhas lidas → <b>{fmt.int(p.pedidos)} pedidos</b>
          {" "}({fmt.int(p.pendentes)} ainda não expedidos)
        </p>
        {p.avisos.length > 0 && (
          <ul className="revisao-avisos">{p.avisos.map((a) => <li key={a}>{a}</li>)}</ul>
        )}

        <div className="revisao-grade">
          <div>
            <h3>Colunas</h3>
            <table className="mapa">
              <tbody>
                {p.campos.map((c) => (
                  <tr key={c.campo}>
                    <th scope="row"><label htmlFor={`campo-${c.campo}`}>{c.nome}</label></th>
                    <td>
                      <select id={`campo-${c.campo}`} value={c.coluna ?? ""} disabled={ocupado}
                        onChange={(e) => executar(() => ajustarPlanilha(p.id, { mapeamento: { [c.campo]: e.target.value || null } }))}>
                        <option value="">Não tem na planilha</option>
                        {p.colunas.map((col) => (
                          <option key={col} value={col} disabled={usadas.has(col) && col !== c.coluna}>{col}</option>
                        ))}
                      </select>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div>
            <h3>Horário de corte</h3>
            {p.faltam_cortes.length > 0 && (
              <p className="nota-corte">Preciso do horário de corte de {p.faltam_cortes.length === 1 ? "uma transportadora" : `${p.faltam_cortes.length} transportadoras`} para montar o plano.</p>
            )}
            <table className="mapa">
              <tbody>
                {p.cortes.map((c) => (
                  <tr key={c.transportadora} data-falta={!c.horario}>
                    <th scope="row"><label htmlFor={`corte-${c.transportadora}`}>{c.transportadora}</label></th>
                    <td>
                      <input id={`corte-${c.transportadora}`} type="time" defaultValue={c.horario ?? ""}
                        onChange={(e) => {
                          // o campo de hora só entrega valor quando HH:MM está completo
                          const v = e.target.value;
                          if (/^\d{2}:\d{2}$/.test(v) && v !== c.horario)
                            executar(() => ajustarPlanilha(p.id, { cortes: { [c.transportadora]: v } }));
                        }} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {erro && <div className="erro" role="alert">{erro}</div>}
        <p className="privacidade">
          Colunas que o plano não usa, como nome ou CPF de cliente, são ignoradas. A planilha fica só na memória do
          servidor, só você tem acesso, e ela é apagada em até {Math.max(1, Math.round(p.expira_em_min / 60))} h.
        </p>
        <div className="acoes">
          <button className="botao" disabled={!p.pronta || ocupado} onClick={() => { definir(p); setRevisando(null); }}>
            {ocupado ? "Organizando…" : "Gerar plano com esta planilha"}
          </button>
          <button className="botao contorno" onClick={descartar} disabled={ocupado}>Cancelar</button>
        </div>
      </section>
    );
  }

  return (
    <div className={`fonte-dados${arrastando ? " arrastando" : ""}`}
      onDragOver={(e) => { e.preventDefault(); setArrastando(true); }}
      onDragLeave={() => setArrastando(false)}
      onDrop={(e) => { e.preventDefault(); setArrastando(false); escolher(e.dataTransfer.files); }}>
      {seletor}
      {ativa ? (
        <>
          <span>Plano da sua planilha <b>{ativa.arquivo}</b> · {fmt.int(ativa.pedidos)} pedidos</span>
          <span className="fonte-acoes">
            <button className="link" onClick={() => setRevisando(ativa)}>Revisar colunas</button>
            <button className="link" onClick={descartar}>Voltar aos dados {origemBase === "banco" ? "da operação" : "de demonstração"}</button>
          </span>
        </>
      ) : (
        <>
          <span>
            {ocupado ? "Lendo a planilha…" : origemBase === "banco" ? "Plano com os dados da operação." : "Plano com dados de demonstração."}
            {!ocupado && " Tem a sua planilha de pedidos? Qualquer formato serve: Excel, CSV, ODS ou JSON."}
          </span>
          <span className="fonte-acoes">
            <button className="botao contorno" disabled={ocupado} onClick={() => entrada.current?.click()}>
              Usar minha planilha
            </button>
          </span>
        </>
      )}
      {erro && <div className="erro fonte-erro" role="alert">{erro}</div>}
    </div>
  );
}
