import React, { useEffect, useState } from 'react';
import { SlidersHorizontal } from 'lucide-react';
import { Modal } from '../Modal';
import { apiRequest } from '../../lib/api';
import { normalizeDecimalInput } from '../../lib/format';
import type { Cidade, ViagemCompletaResponse, ViagemResumoLista } from '../../types';

interface Props {
  open: boolean;
  onClose: () => void;
  viagem: ViagemResumoLista;
  cidades: Cidade[];
  onSaved: (resp: ViagemCompletaResponse) => void;
}

export function ConfigViagemModal({ open, onClose, viagem, cidades, onSaved }: Props) {
  const [titulo, setTitulo] = useState(viagem.titulo);
  const [cidadeOrigem, setCidadeOrigem] = useState('');
  const [qtdViajantes, setQtdViajantes] = useState(String(viagem.qtd_viajantes));
  const [gasolina, setGasolina] = useState(viagem.preco_combustivel_padrao);
  const [alcool, setAlcool] = useState(viagem.preco_alcool_padrao);
  const [erro, setErro] = useState('');
  const [salvando, setSalvando] = useState(false);

  useEffect(() => {
    if (!open) return;
    setErro('');
    setTitulo(viagem.titulo);
    setCidadeOrigem(viagem.cidade_origem?.toString() ?? '');
    setQtdViajantes(String(viagem.qtd_viajantes));
    setGasolina(viagem.preco_combustivel_padrao);
    setAlcool(viagem.preco_alcool_padrao);
  }, [open, viagem]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErro('');
    setSalvando(true);
    try {
      const resp = await apiRequest<ViagemCompletaResponse>(`/api/viagens/${viagem.id}/`, {
        method: 'PATCH',
        body: {
          titulo: titulo.trim(),
          ...(cidadeOrigem ? { cidade_origem: Number(cidadeOrigem) } : {}),
          qtd_viajantes: Math.max(1, parseInt(qtdViajantes, 10) || 1),
          preco_combustivel_padrao: normalizeDecimalInput(gasolina),
          preco_alcool_padrao: normalizeDecimalInput(alcool),
        },
      });
      onSaved(resp);
      onClose();
    } catch (err) {
      setErro(err instanceof Error ? err.message : 'Erro ao salvar configurações.');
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
          <SlidersHorizontal className="h-4 w-4 text-indigo-600" />
          Configurações da Viagem
        </>
      }
      maxWidthClass="max-w-sm"
    >
      <form onSubmit={handleSubmit} className="space-y-3">
        {erro && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {erro}
          </div>
        )}

        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">Título</label>
          <input
            type="text"
            required
            value={titulo}
            onChange={(e) => setTitulo(e.target.value)}
            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">Qtd. Viajantes</label>
          <input
            type="number"
            min={1}
            required
            value={qtdViajantes}
            onChange={(e) => setQtdViajantes(e.target.value)}
            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div>
          <label htmlFor="config-origem" className="mb-1 block text-xs font-semibold text-slate-700">Cidade de origem</label>
          <select id="config-origem" value={cidadeOrigem} onChange={(e) => setCidadeOrigem(e.target.value)}
            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm">
            <option value="" disabled>Selecione a cidade</option>
            {cidades.map((cidade) => <option key={cidade.id} value={cidade.id}>{cidade.nome} · {cidade.estado}</option>)}
          </select>
        </div>

        <div className="grid grid-cols-2 gap-2">
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Gasolina (R$/L)</label>
            <input
              type="text"
              required
              value={gasolina}
              onChange={(e) => setGasolina(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Álcool (R$/L)</label>
            <input
              type="text"
              required
              value={alcool}
              onChange={(e) => setAlcool(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </div>

        <button
          type="submit"
          disabled={salvando}
          className="w-full rounded-xl bg-indigo-600 py-2.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
        >
          {salvando ? 'Salvando...' : 'Salvar Padrões'}
        </button>
      </form>
    </Modal>
  );
}
