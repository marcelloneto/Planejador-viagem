import React, { useState } from 'react';
import { FileJson } from 'lucide-react';
import { Modal } from '../Modal';
import { apiRequest } from '../../lib/api';
import type { ViagemCompletaResponse } from '../../types';

interface Props {
  open: boolean;
  onClose: () => void;
  viagemId: number;
  onImported: (resp: ViagemCompletaResponse) => void;
}

export function ImportarJsonModal({ open, onClose, viagemId, onImported }: Props) {
  const [rawJson, setRawJson] = useState('');
  const [erro, setErro] = useState('');
  const [importando, setImportando] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErro('');
    setImportando(true);
    try {
      const resp = await apiRequest<ViagemCompletaResponse>(
        `/api/viagens/${viagemId}/importar-json/`,
        { method: 'POST', body: { payload: rawJson } }
      );
      setRawJson('');
      onImported(resp);
      onClose();
    } catch (err) {
      setErro(err instanceof Error ? err.message : 'Erro ao importar JSON.');
    } finally {
      setImportando(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={
        <>
          <FileJson className="h-4 w-4 text-emerald-600" />
          Importar Lote via JSON
        </>
      }
      maxWidthClass="max-w-2xl"
    >
      <form onSubmit={handleSubmit} className="space-y-3">
        <p className="text-xs text-slate-600">
          Cole o JSON no formato agrupado (
          <code className="rounded bg-slate-100 px-1 py-0.5 text-[11px]">
            {'{"deslocamentos": [...], "hospedagens": [...], "passeios": [...], "links_salvos": [...]}'}
          </code>
          ) ou como lista de itens com o campo{' '}
          <code className="rounded bg-slate-100 px-1 py-0.5 text-[11px]">&quot;tipo&quot;</code>.
        </p>

        {erro && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {erro}
          </div>
        )}

        <textarea
          rows={11}
          required
          value={rawJson}
          onChange={(e) => setRawJson(e.target.value)}
          placeholder='{"hospedagens": [{"cidade_nome": "Porto de Galinhas", "cidade_estado": "PE", "nome": "Hotel Exemplo", "valor_diaria": 450.00}]}'
          className="w-full rounded-xl border border-slate-300 p-3 font-mono text-xs outline-none focus:border-indigo-500"
        />

        <div className="flex justify-end gap-2 border-t border-slate-100 pt-3">
          <button
            type="button"
            onClick={onClose}
            className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50"
          >
            Cancelar
          </button>
          <button
            type="submit"
            disabled={importando}
            className="rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-60"
          >
            {importando ? 'Importando...' : 'Importar Registros'}
          </button>
        </div>
      </form>
    </Modal>
  );
}
