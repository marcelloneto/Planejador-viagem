import React, { useEffect, useState } from 'react';
import { Car, Pencil, Plus, Trash2 } from 'lucide-react';
import { apiRequest } from '../lib/api';
import { normalizeDecimalInput } from '../lib/format';
import { Modal } from '../components/Modal';
import type { TipoCombustivelVeiculo, Veiculo } from '../types';

interface VeiculoFormState {
  apelido: string;
  modelo: string;
  tipo_combustivel: TipoCombustivelVeiculo;
  consumo_rodoviario_km_l: string;
  consumo_urbano_km_l: string;
  consumo_alcool_rodoviario_km_l: string;
  consumo_alcool_urbano_km_l: string;
  capacidade_tanque_litros: string;
  eh_proprio: boolean;
  ativo: boolean;
}

const ESTADO_INICIAL: VeiculoFormState = {
  apelido: '',
  modelo: '',
  tipo_combustivel: 'FLEX',
  consumo_rodoviario_km_l: '12.00',
  consumo_urbano_km_l: '',
  consumo_alcool_rodoviario_km_l: '',
  consumo_alcool_urbano_km_l: '',
  capacidade_tanque_litros: '',
  eh_proprio: true,
  ativo: true,
};

const COMBUSTIVEIS: Array<{ value: TipoCombustivelVeiculo; label: string }> = [
  { value: 'FLEX', label: 'Flex' },
  { value: 'GASOLINA', label: 'Gasolina' },
  { value: 'ETANOL', label: 'Etanol' },
  { value: 'DIESEL', label: 'Diesel' },
  { value: 'HIBRIDO', label: 'Híbrido' },
  { value: 'ELETRICO', label: 'Elétrico (kWh)' },
];

export function VeiculosPage() {
  const [veiculos, setVeiculos] = useState<Veiculo[]>([]);
  const [loading, setLoading] = useState(true);
  const [erro, setErro] = useState('');
  const [formNovo, setFormNovo] = useState<VeiculoFormState>(ESTADO_INICIAL);
  const [salvandoNovo, setSalvandoNovo] = useState(false);

  const [editando, setEditando] = useState<Veiculo | null>(null);
  const [formEdit, setFormEdit] = useState<VeiculoFormState>(ESTADO_INICIAL);
  const [salvandoEdit, setSalvandoEdit] = useState(false);

  const carregar = async () => {
    try {
      const data = await apiRequest<Veiculo[]>('/api/veiculos/');
      setVeiculos(data);
    } catch (err) {
      setErro(err instanceof Error ? err.message : 'Erro ao carregar veículos.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    carregar();
  }, []);

  const montarPayload = (f: VeiculoFormState) => ({
    apelido: f.apelido.trim(),
    modelo: f.modelo.trim(),
    tipo_combustivel: f.tipo_combustivel,
    consumo_rodoviario_km_l: normalizeDecimalInput(f.consumo_rodoviario_km_l) || '12.00',
    consumo_urbano_km_l: normalizeDecimalInput(f.consumo_urbano_km_l) || null,
    consumo_alcool_rodoviario_km_l: normalizeDecimalInput(f.consumo_alcool_rodoviario_km_l) || null,
    consumo_alcool_urbano_km_l: normalizeDecimalInput(f.consumo_alcool_urbano_km_l) || null,
    capacidade_tanque_litros: normalizeDecimalInput(f.capacidade_tanque_litros) || null,
    eh_proprio: f.eh_proprio,
    ativo: f.ativo,
  });

  const handleCriar = async (e: React.FormEvent) => {
    e.preventDefault();
    setErro('');
    setSalvandoNovo(true);
    try {
      await apiRequest('/api/veiculos/', { method: 'POST', body: montarPayload(formNovo) });
      setFormNovo(ESTADO_INICIAL);
      await carregar();
    } catch (err) {
      setErro(err instanceof Error ? err.message : 'Erro ao cadastrar veículo.');
    } finally {
      setSalvandoNovo(false);
    }
  };

  const abrirEdicao = (v: Veiculo) => {
    setEditando(v);
    setFormEdit({
      apelido: v.apelido,
      modelo: v.modelo || '',
      tipo_combustivel: v.tipo_combustivel,
      consumo_rodoviario_km_l: v.consumo_rodoviario_km_l || '',
      consumo_urbano_km_l: v.consumo_urbano_km_l || '',
      consumo_alcool_rodoviario_km_l: v.consumo_alcool_rodoviario_km_l || '',
      consumo_alcool_urbano_km_l: v.consumo_alcool_urbano_km_l || '',
      capacidade_tanque_litros: v.capacidade_tanque_litros || '',
      eh_proprio: v.eh_proprio,
      ativo: v.ativo,
    });
  };

  const handleSalvarEdicao = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editando) return;
    setErro('');
    setSalvandoEdit(true);
    try {
      await apiRequest(`/api/veiculos/${editando.id}/`, {
        method: 'PATCH',
        body: montarPayload(formEdit),
      });
      setEditando(null);
      await carregar();
    } catch (err) {
      setErro(err instanceof Error ? err.message : 'Erro ao atualizar veículo.');
    } finally {
      setSalvandoEdit(false);
    }
  };

  const handleExcluir = async (v: Veiculo) => {
    if (!window.confirm(`Remover o veículo "${v.apelido}"?`)) return;
    try {
      await apiRequest(`/api/veiculos/${v.id}/`, { method: 'DELETE' });
      setVeiculos((prev) => prev.filter((item) => item.id !== v.id));
    } catch (err) {
      setErro(err instanceof Error ? err.message : 'Erro ao remover veículo.');
    }
  };

  const renderCampos = (
    f: VeiculoFormState,
    setF: React.Dispatch<React.SetStateAction<VeiculoFormState>>
  ) => (
    <div className="space-y-3">
      <div>
        <label className="mb-1 block text-xs font-semibold text-slate-700">Apelido / Identificação</label>
        <input
          type="text"
          required
          value={f.apelido}
          onChange={(e) => setF({ ...f, apelido: e.target.value })}
          placeholder="Ex.: Meu Civic, Hatch 1.0 Aluguel"
          className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500"
        />
      </div>
      <div className="grid grid-cols-12 gap-2">
        <div className="col-span-5">
          <label className="mb-1 block text-xs font-semibold text-slate-700">Modelo / Ano</label>
          <input
            type="text"
            value={f.modelo}
            onChange={(e) => setF({ ...f, modelo: e.target.value })}
            className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm outline-none focus:border-indigo-500"
          />
        </div>
        <div className="col-span-4">
          <label className="mb-1 block text-xs font-semibold text-slate-700">Combustível</label>
          <select
            value={f.tipo_combustivel}
            onChange={(e) => setF({ ...f, tipo_combustivel: e.target.value as TipoCombustivelVeiculo })}
            className="w-full rounded-xl border border-slate-300 bg-white px-2.5 py-2 text-sm outline-none focus:border-indigo-500"
          >
            {COMBUSTIVEIS.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </select>
        </div>
        <div className="col-span-3">
          <label className="mb-1 block text-xs font-semibold text-slate-700">Tanque (L)</label>
          <input
            type="text"
            value={f.capacidade_tanque_litros}
            onChange={(e) => setF({ ...f, capacidade_tanque_litros: e.target.value })}
            className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm outline-none focus:border-indigo-500"
          />
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2">
        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">Gasolina Estrada (km/L)</label>
          <input
            type="text"
            required
            value={f.consumo_rodoviario_km_l}
            onChange={(e) => setF({ ...f, consumo_rodoviario_km_l: e.target.value })}
            className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm outline-none focus:border-indigo-500"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">Gasolina Urbano (km/L)</label>
          <input
            type="text"
            value={f.consumo_urbano_km_l}
            onChange={(e) => setF({ ...f, consumo_urbano_km_l: e.target.value })}
            className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm outline-none focus:border-indigo-500"
          />
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2">
        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">Álcool Estrada (km/L)</label>
          <input
            type="text"
            value={f.consumo_alcool_rodoviario_km_l}
            onChange={(e) => setF({ ...f, consumo_alcool_rodoviario_km_l: e.target.value })}
            className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm outline-none focus:border-indigo-500"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">Álcool Urbano (km/L)</label>
          <input
            type="text"
            value={f.consumo_alcool_urbano_km_l}
            onChange={(e) => setF({ ...f, consumo_alcool_urbano_km_l: e.target.value })}
            className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm outline-none focus:border-indigo-500"
          />
        </div>
      </div>

      <div className="flex items-center justify-between pt-1 text-xs font-medium text-slate-700">
        <label className="flex items-center gap-2">
          <input
            type="checkbox"
            checked={f.eh_proprio}
            onChange={(e) => setF({ ...f, eh_proprio: e.target.checked })}
            className="h-4 w-4 rounded border-slate-300 text-indigo-600"
          />
          Veículo próprio
        </label>
        <label className="flex items-center gap-2">
          <input
            type="checkbox"
            checked={f.ativo}
            onChange={(e) => setF({ ...f, ativo: e.target.checked })}
            className="h-4 w-4 rounded border-slate-300 text-indigo-600"
          />
          Ativo para viagens
        </label>
      </div>
    </div>
  );

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      <div className="lg:col-span-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-4 flex items-center gap-2 text-base font-bold text-slate-900">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-100 text-indigo-600">
              <Plus className="h-4 w-4" />
            </span>
            Cadastrar Veículo
          </h2>

          {erro && (
            <div className="mb-3 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {erro}
            </div>
          )}

          <form onSubmit={handleCriar} className="space-y-4">
            {renderCampos(formNovo, setFormNovo)}
            <button
              type="submit"
              disabled={salvandoNovo}
              className="w-full rounded-xl bg-indigo-600 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 disabled:opacity-60"
            >
              {salvandoNovo ? 'Salvando...' : 'Salvar Veículo'}
            </button>
          </form>
        </div>
      </div>

      <div className="lg:col-span-8">
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
          <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
            <h1 className="flex items-center gap-2 text-base font-bold text-slate-900">
              <Car className="h-4 w-4 text-indigo-600" />
              Veículos Disponíveis ({veiculos.length})
            </h1>
          </div>

          {loading ? (
            <div className="p-8 text-center text-sm text-slate-500">Carregando veículos...</div>
          ) : veiculos.length === 0 ? (
            <div className="p-8 text-center text-sm text-slate-500">
              Nenhum veículo cadastrado ainda. Adicione ao lado para usar nos cálculos rodoviários.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Veículo</th>
                    <th className="px-4 py-3">Tipo</th>
                    <th className="px-4 py-3">Combustível</th>
                    <th className="px-4 py-3">Consumos (km/L)</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3 text-right">Ações</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {veiculos.map((v) => (
                    <tr key={v.id} className="hover:bg-slate-50/70">
                      <td className="px-4 py-3">
                        <div className="font-semibold text-slate-900">{v.apelido}</div>
                        {v.modelo && <div className="text-xs text-slate-500">{v.modelo}</div>}
                      </td>
                      <td className="px-4 py-3">
                        <span
                          className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${
                            v.eh_proprio
                              ? 'bg-emerald-50 text-emerald-700'
                              : 'bg-sky-50 text-sky-700'
                          }`}
                        >
                          {v.eh_proprio ? 'Próprio' : 'Aluguel / Ref.'}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-700">{v.tipo_combustivel_display}</td>
                      <td className="px-4 py-3 text-xs">
                        <div>
                          <span className="font-semibold text-slate-800">Gasolina:</span>{' '}
                          {v.consumo_rodoviario_km_l} est.
                          {v.consumo_urbano_km_l ? ` / ${v.consumo_urbano_km_l} urb.` : ''}
                        </div>
                        <div className="text-emerald-700">
                          <span className="font-semibold">Álcool:</span>{' '}
                          {v.consumo_alcool_rodoviario_km_l || '-'} est.
                          {v.consumo_alcool_urbano_km_l ? ` / ${v.consumo_alcool_urbano_km_l} urb.` : ''}
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <span
                          className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${
                            v.ativo ? 'bg-indigo-50 text-indigo-700' : 'bg-slate-100 text-slate-500'
                          }`}
                        >
                          {v.ativo ? 'Ativo' : 'Inativo'}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-right">
                        <div className="inline-flex items-center gap-1">
                          <button
                            type="button"
                            onClick={() => abrirEdicao(v)}
                            className="rounded-lg p-1.5 text-slate-500 transition hover:bg-indigo-50 hover:text-indigo-600"
                            title="Editar"
                          >
                            <Pencil className="h-4 w-4" />
                          </button>
                          <button
                            type="button"
                            onClick={() => handleExcluir(v)}
                            className="rounded-lg p-1.5 text-slate-500 transition hover:bg-rose-50 hover:text-rose-600"
                            title="Remover"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      <Modal
        open={Boolean(editando)}
        onClose={() => setEditando(null)}
        title={`Editar Veículo: ${editando?.apelido ?? ''}`}
        maxWidthClass="max-w-lg"
      >
        <form onSubmit={handleSalvarEdicao} className="space-y-4">
          {renderCampos(formEdit, setFormEdit)}
          <div className="flex justify-end gap-2 border-t border-slate-100 pt-3">
            <button
              type="button"
              onClick={() => setEditando(null)}
              className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={salvandoEdit}
              className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              {salvandoEdit ? 'Salvando...' : 'Salvar Alterações'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
