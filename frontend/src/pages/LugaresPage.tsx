import React, { useEffect, useState } from 'react';
import { MapPin, Plane, Plus, Trash2 } from 'lucide-react';
import { apiRequest } from '../lib/api';
import type { Cidade } from '../types';

export function LugaresPage() {
  const [cidades, setCidades] = useState<Cidade[]>([]);
  const [loading, setLoading] = useState(true);
  const [erro, setErro] = useState('');
  const [sucesso, setSucesso] = useState('');

  const [nomeCidade, setNomeCidade] = useState('');
  const [estado, setEstado] = useState('');
  const [pais, setPais] = useState('Brasil');

  const [aeroCidadeId, setAeroCidadeId] = useState('');
  const [iata, setIata] = useState('');
  const [nomeAero, setNomeAero] = useState('');

  const carregar = async () => {
    try {
      const data = await apiRequest<Cidade[]>('/api/cidades/');
      setCidades(data);
    } catch (err) {
      setErro(err instanceof Error ? err.message : 'Erro ao carregar cidades.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    carregar();
  }, []);

  const handleAddCidade = async (e: React.FormEvent) => {
    e.preventDefault();
    setErro('');
    setSucesso('');
    try {
      const c = await apiRequest<Cidade>('/api/cidades/', {
        method: 'POST',
        body: {
          nome: nomeCidade.trim(),
          estado: estado.trim().toUpperCase(),
          pais: pais.trim() || 'Brasil',
        },
      });
      setNomeCidade('');
      setEstado('');
      setSucesso(`Cidade "${c.nome} - ${c.estado}" adicionada!`);
      await carregar();
    } catch (err) {
      setErro(err instanceof Error ? err.message : 'Não foi possível adicionar a cidade.');
    }
  };

  const handleAddAeroporto = async (e: React.FormEvent) => {
    e.preventDefault();
    setErro('');
    setSucesso('');
    try {
      await apiRequest('/api/aeroportos/', {
        method: 'POST',
        body: {
          cidade: Number(aeroCidadeId),
          codigo_iata: iata.trim().toUpperCase(),
          nome: nomeAero.trim(),
        },
      });
      setIata('');
      setNomeAero('');
      setSucesso(`Aeroporto "${iata.trim().toUpperCase()}" adicionado!`);
      await carregar();
    } catch (err) {
      setErro(err instanceof Error ? err.message : 'Não foi possível adicionar o aeroporto.');
    }
  };

  const handleExcluirCidade = async (c: Cidade) => {
    if (!window.confirm(`Remover "${c.nome} - ${c.estado}"?`)) return;
    setErro('');
    setSucesso('');
    try {
      await apiRequest(`/api/cidades/${c.id}/`, { method: 'DELETE' });
      await carregar();
    } catch (err) {
      setErro(err instanceof Error ? err.message : 'Não foi possível remover a cidade.');
    }
  };

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      <div className="space-y-4 lg:col-span-4">
        {erro && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-700">
            {erro}
          </div>
        )}
        {sucesso && (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs text-emerald-700">
            {sucesso}
          </div>
        )}

        {/* Nova Cidade */}
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900">
            <Plus className="h-4 w-4 text-indigo-600" />
            Nova Cidade
          </h2>
          <form onSubmit={handleAddCidade} className="space-y-3">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Nome da Cidade</label>
              <input
                type="text"
                required
                value={nomeCidade}
                onChange={(e) => setNomeCidade(e.target.value)}
                placeholder="Ex.: Porto de Galinhas"
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500"
              />
            </div>
            <div className="grid grid-cols-12 gap-2">
              <div className="col-span-4">
                <label className="mb-1 block text-xs font-semibold text-slate-700">UF</label>
                <input
                  type="text"
                  required
                  value={estado}
                  onChange={(e) => setEstado(e.target.value)}
                  placeholder="PE"
                  className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm uppercase outline-none focus:border-indigo-500"
                />
              </div>
              <div className="col-span-8">
                <label className="mb-1 block text-xs font-semibold text-slate-700">País</label>
                <input
                  type="text"
                  value={pais}
                  onChange={(e) => setPais(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm outline-none focus:border-indigo-500"
                />
              </div>
            </div>
            <button
              type="submit"
              className="w-full rounded-xl bg-indigo-600 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              Adicionar Cidade
            </button>
          </form>
        </div>

        {/* Novo Aeroporto */}
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900">
            <Plane className="h-4 w-4 text-sky-600" />
            Novo Aeroporto
          </h2>
          <form onSubmit={handleAddAeroporto} className="space-y-3">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Cidade</label>
              <select
                required
                value={aeroCidadeId}
                onChange={(e) => setAeroCidadeId(e.target.value)}
                className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-500"
              >
                <option value="">Selecione...</option>
                {cidades.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.nome} - {c.estado}
                  </option>
                ))}
              </select>
            </div>
            <div className="grid grid-cols-12 gap-2">
              <div className="col-span-4">
                <label className="mb-1 block text-xs font-semibold text-slate-700">IATA</label>
                <input
                  type="text"
                  required
                  maxLength={3}
                  value={iata}
                  onChange={(e) => setIata(e.target.value)}
                  placeholder="REC"
                  className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm uppercase outline-none focus:border-indigo-500"
                />
              </div>
              <div className="col-span-8">
                <label className="mb-1 block text-xs font-semibold text-slate-700">Nome do Aeroporto</label>
                <input
                  type="text"
                  required
                  value={nomeAero}
                  onChange={(e) => setNomeAero(e.target.value)}
                  placeholder="Guararapes"
                  className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm outline-none focus:border-indigo-500"
                />
              </div>
            </div>
            <button
              type="submit"
              className="w-full rounded-xl bg-slate-900 py-2 text-xs font-semibold text-white hover:bg-slate-800"
            >
              Adicionar Aeroporto
            </button>
          </form>
        </div>
      </div>

      {/* Tabela */}
      <div className="lg:col-span-8">
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
          <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
            <h1 className="flex items-center gap-2 text-base font-bold text-slate-900">
              <MapPin className="h-4 w-4 text-indigo-600" />
              Base Geográfica Cadastrada ({cidades.length} cidades)
            </h1>
          </div>

          {loading ? (
            <div className="p-8 text-center text-sm text-slate-500">Carregando cidades...</div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Cidade</th>
                    <th className="px-4 py-3">UF</th>
                    <th className="px-4 py-3">Aeroportos (IATA)</th>
                    <th className="px-4 py-3 text-right">Ações</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {cidades.map((c) => (
                    <tr key={c.id} className="hover:bg-slate-50/70">
                      <td className="px-4 py-2.5 font-semibold text-slate-900">{c.nome}</td>
                      <td className="px-4 py-2.5 text-xs text-slate-600">{c.estado}</td>
                      <td className="px-4 py-2.5">
                        <div className="flex flex-wrap gap-1.5">
                          {c.aeroportos.length > 0 ? (
                            c.aeroportos.map((a) => (
                              <span
                                key={a.id}
                                className="inline-flex items-center rounded-md bg-sky-50 px-2 py-0.5 text-xs font-medium text-sky-700"
                              >
                                {a.codigo_iata} — {a.nome}
                              </span>
                            ))
                          ) : (
                            <span className="text-xs text-slate-400">—</span>
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-2.5 text-right">
                        <button
                          type="button"
                          onClick={() => handleExcluirCidade(c)}
                          className="rounded-lg p-1.5 text-slate-400 transition hover:bg-rose-50 hover:text-rose-600"
                          title="Excluir cidade"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
