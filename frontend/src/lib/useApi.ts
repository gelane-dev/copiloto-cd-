"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ErroApi, obter, qs } from "./api";

type Estado<T> = { dados?: T; erro?: string; carregando: boolean };

/** Busca na API com espera curta (debounce) e cancela a busca anterior quando os parâmetros mudam. */
export function useApi<T>(caminho: string | null, params: Parameters<typeof qs>[0] = {}, esperaMs = 250) {
  const chave = caminho ? caminho + qs(params) : null;
  const [estado, setEstado] = useState<Estado<T>>({ carregando: !!caminho });
  const [tentativa, setTentativa] = useState(0);
  const paramsRef = useRef(params);
  paramsRef.current = params;

  useEffect(() => {
    if (!caminho) return;
    const ctrl = new AbortController();
    setEstado((e) => ({ ...e, carregando: true, erro: undefined }));
    const t = setTimeout(async () => {
      try {
        const dados = await obter<T>(caminho, paramsRef.current, ctrl.signal);
        setEstado({ dados, carregando: false });
      } catch (e) {
        if (ctrl.signal.aborted) return;
        const msg = e instanceof ErroApi ? e.message : "Sem conexão com o servidor.";
        setEstado((anterior) => ({ dados: anterior.dados, erro: msg, carregando: false }));
      }
    }, esperaMs);
    return () => {
      clearTimeout(t);
      ctrl.abort();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chave, tentativa]);

  const tentar = useCallback(() => setTentativa((n) => n + 1), []);
  return { ...estado, tentar };
}
