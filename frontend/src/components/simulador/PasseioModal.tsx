import React, { useEffect, useState } from 'react';
import { Camera, Trash2 } from 'lucide-react';
import { Modal } from '../Modal';
import { apiRequest } from '../../lib/api';
import { normalizeDecimalInput, toDateTimeLocal } from '../../lib/format';
import type { Cidade, Passeio, ViagemCompletaResponse } from '../../types';

interface Props {
  open: boolean;
  onClose: () => void;
  viagemId: number;
  editando: Passeio | null;
  cidades: Cidade[];
  onSaved: (resp: ViagemCompletaResponse) => void;
}

export function PasseioModal({
  open,
  onClose,
  viagemId,
  editando,
  cidades,
  onSaved,
}: Props) {
  const [cidadeId, setCidadeId] = useState('');
  const [nome, setNome] = useState('');
  const [descricao, setDescricao] = useState('');
  const [inicio, setInicio] = useState('');
  const [duracao, setDuracao] = useState('2.0');
  const [custoUnit, setCustoUnit] = useState('0.00');
  const [custoLocal, setCustoLocal] = useState('0.00');
  const [linkRef, setLinkRef] = useState('');
  const [selecionado, setSelecionado] = useState(true);
  const [erro, setErro] = useState('');
  const [salvando, setSalvando] = useState(false);

  useEffect(() => {
    if (!open) return;
    setErro('');
    if (editando) {
      setCidadeId(String(editando.cidade));
      setNome(editando.nome);
      setDescricao(editando.descricao || '');
      setInicio(toDateTimeLocal(editando.data_hora_inicio));
      setDuracao(editando.duracao_horas || '2.0');
      setCustoUnit(editando.custo_unitario || '0.00');
      setCustoLocal(editando.custo_deslocamento_local || '0.00');
      setLinkRef(editando.link_referencia || '');
      setSelecionado(editando.selecionado);
    } else {
      setCidadeId('');
      setNome('');
      setDescricao('');
      setInicio('');
      setDuracao('2.0');
      setCustoUnit('0.00');
      setCustoLocal('0.00');
      setLinkRef('');
      setSelecionado(true);
    }
  }, [open, editando]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErro('');
    setSalvando(true);
    try {
      const url = editando
        ? `/api/viagens/${viagemId}/passeios/${editando.id}/`
        : `/api/viagens/${viagemId}/passeios/`;
      const resp = await apiRequest<ViagemCompletaResponse>(url, {
        method: editando ? 'PATCH' : 'POST',
        body: {
          cidade: Number(cidadeId),
          nome: nome.trim(),
          descricao: descricao.trim(),
          data_hora_inicio: inicio,
          duracao_horas: normalizeDecimalInput(duracao) || '2.0',
          custo_unitario: normalizeDecimalInput(custoUnit) || '0.00',
          custo_deslocamento_local: normalizeDecimalInput(custoLocal) || '0.00',
          link_referencia: linkRef.trim(),
          selecionado,
        },
      });
      onSaved(resp);
      onClose();
    } catch (err) {
      setErro(err instanceof Error ? err.message : 'Erro ao salvar passeio.');
    } finally {
      setSalvando(false);
    }
  };

  const handleExcluir = async () => {
    if (!editando) return;
    if (!window.confirm(`Excluir o passeio "${editando.nome}"?`)) return;
    setSalvando(true);
    try {
      const resp = await apiRequest<ViagemCompletaResponse>(
        `/api/viagens/${viagemId}/passeios/${editando.id}/`,
        { method: 'DELETE' }
      );
      onSaved(resp);
      onClose();
    } catch (err) {
      setErro(err instanceof Error ? err.message : 'Erro ao excluir.');
    } finally {
      setSalvando(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={
        <>
          <Camera className="h-4 w-4 text-emerald-600" />
          {editando ? 'Editar Passeio' : 'Novo Passeio / Atividade'}
        </>
      }
      maxWidthClass="max-w-lg"
    >
      <form onSubmit={handleSubmit} className="space-y-3">
        {erro && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {erro}
          </div>
        )}

        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">Cidade</label>
          <select
            required
            value={cidadeId}
            onChange={(e) => setCidadeId(e.target.value)}
            className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">Selecione...</option>
            {cidades.map((c) => (
              <option key={c.id} value={c.id}>
                {c.nome} - {c.estado}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">Nome do Passeio</label>
          <input
            type="text"
            required
            value={nome}
            onChange={(e) => setNome(e.target.value)}
            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div className="grid grid-cols-12 gap-2">
          <div className="col-span-7">
            <label className="mb-1 block text-xs font-semibold text-slate-700">Data/Hora Início</label>
            <input
              type="datetime-local"
              required
              value={inicio}
              onChange={(e) => setInicio(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm"
            />
          </div>
          <div className="col-span-5">
            <label className="mb-1 block text-xs font-semibold text-slate-700">Duração (h)</label>
            <input
              type="text"
              value={duracao}
              onChange={(e) => setDuracao(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm"
            />
          </div>
        </div>

        <div className="grid grid-cols-2 gap-2">
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Ingresso / Pessoa (R$)</label>
            <input
              type="text"
              value={custoUnit}
              onChange={(e) => setCustoUnit(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Deslocamento Local (R$)</label>
            <input
              type="text"
              value={custoLocal}
              onChange={(e) => setCustoLocal(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm"
            />
          </div>
        </div>

        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">Descrição</label>
          <textarea
            rows={2}
            value={descricao}
            onChange={(e) => setDescricao(e.target.value)}
            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">Link de Referência</label>
          <input
            type="url"
            value={linkRef}
            onChange={(e) => setLinkRef(e.target.value)}
            placeholder="https://..."
            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <label className="flex items-center gap-2 text-xs font-semibold text-slate-700">
          <input
            type="checkbox"
            checked={selecionado}
            onChange={(e) => setSelecionado(e.target.checked)}
            className="h-4 w-4 rounded border-slate-300 text-indigo-600"
          />
          Ativo no cronograma
        </label>

        <div className="flex items-center justify-between border-t border-slate-100 pt-3">
          <div>
            {editando && (
              <button
                type="button"
                onClick={handleExcluir}
                className="inline-flex items-center gap-1 rounded-xl px-3 py-2 text-xs font-semibold text-rose-600 hover:bg-rose-50"
              >
                <Trash2 className="h-3.5 w-3.5" />
                Excluir
              </button>
            )}
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={salvando}
              className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              {salvando ? 'Salvando...' : 'Salvar Passeio'}
            </button>
          </div>
        </div>
      </form>
    </Modal>
  );
}
