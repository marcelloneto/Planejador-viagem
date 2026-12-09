import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Building2,
  Camera,
  Link2,
  Plane,
  Plus,
  SlidersHorizontal,
  Trash2,
  Users,
} from 'lucide-react';
import { apiRequest } from '../lib/api';
import { normalizeDecimalInput } from '../lib/format';
import { BuscaPlaces } from '../components/BuscaPlaces';
import type { Cidade, ViagemResumoLista } from '../types';

export function ViagensPage() {
  const navigate = useNavigate();
  const [viagens, setViagens] = useState<ViagemResumoLista[]>([]);
  const [loading, setLoading] = useState(true);
  const [erro, setErro] = useState('');

  const [titulo, setTitulo] = useState('');
  const [cidades, setCidades] = useState<Cidade[]>([]);
  const [cidadeOrigem, setCidadeOrigem] = useState('');
  const [qtdViajantes, setQtdViajantes] = useState('2');
  const [precoGasolina, setPrecoGasolina] = useState('6.10');
  const [precoAlcool, setPrecoAlcool] = useState('4.10');
  const [criando, setCriando] = useState(false);

  const carregar = async () => {
    try {
      const lista = await apiRequest<ViagemResumoLista[]>('/api/viagens/');
      setViagens(lista);
    } catch (err) {
      setErro(err instanceof Error ? err.message : 'Erro ao carregar viagens.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    carregar();
    apiRequest<Cidade[]>('/api/cidades/')
      .then(setCidades)
      .catch((err) => setErro(err instanceof Error ? err.message : 'Erro ao carregar cidades.'));
  }, []);

  const handleCriar = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!titulo.trim() || !cidadeOrigem) return;
    setErro('');
    setCriando(true);
    try {
      const nova = await apiRequest<ViagemResumoLista>('/api/viagens/', {
        method: 'POST',
        body: {
          titulo: titulo.trim(),
          cidade_origem: Number(cidadeOrigem),
          qtd_viajantes: Math.max(1, parseInt(qtdViajantes, 10) || 1),
          preco_combustivel_padrao: normalizeDecimalInput(precoGasolina) || '6.10',
          preco_alcool_padrao: normalizeDecimalInput(precoAlcool) || '4.10',
        },
      });
      navigate(`/viagens/${nova.id}`);
    } catch (err) {
      setErro(err instanceof Error ? err.message : 'Não foi possível criar a viagem.');
    } finally {
      setCriando(false);
    }
  };

  const handleExcluir = async (v: ViagemResumoLista) => {
    if (!window.confirm(`Excluir permanentemente a viagem "${v.titulo}"?`)) return;
    try {
      await apiRequest(`/api/viagens/${v.id}/`, { method: 'DELETE' });
      setViagens((prev) => prev.filter((item) => item.id !== v.id));
    } catch (err) {
      setErro(err instanceof Error ? err.message : 'Erro ao excluir viagem.');
    }
  };

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      {/* Nova Viagem */}
      <div className="lg:col-span-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-4 flex items-center gap-2 text-base font-bold text-slate-900">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-100 text-indigo-600">
              <Plus className="h-4 w-4" />
            </span>
            Nova Viagem
          </h2>

          {erro && (
            <div className="mb-3 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {erro}
            </div>
          )}

          <form onSubmit={handleCriar} className="space-y-3">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Título da Viagem
              </label>
              <input
                type="text"
                value={titulo}
                onChange={(e) => setTitulo(e.target.value)}
                required
                placeholder="Ex.: Férias Nordeste 2027"
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
              />
            </div>

            <div>
              <label htmlFor="origem-viagem" className="mb-1 block text-xs font-semibold text-slate-700">Cidade de origem</label>
              <select id="origem-viagem" required value={cidadeOrigem} onChange={(e) => setCidadeOrigem(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm">
                <option value="">Selecione a cidade</option>
                {cidades.map((cidade) => <option key={cidade.id} value={cidade.id}>{cidade.nome} · {cidade.estado} · {cidade.pais}</option>)}
              </select>
              <BuscaPlaces label="cidade" exigirCidade onSelecionar={(lugar) => setCidadeOrigem(String(lugar.cidade_id))} />
              <Link to="/lugares-app" className="mt-1 inline-block text-xs text-slate-600 underline">Cadastrar outra cidade</Link>
            </div>

            <div className="grid grid-cols-3 gap-2">
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">Viajantes</label>
                <input
                  type="number"
                  min={1}
                  value={qtdViajantes}
                  onChange={(e) => setQtdViajantes(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm outline-none focus:border-indigo-500"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">Gas. (R$/L)</label>
                <input
                  type="text"
                  value={precoGasolina}
                  onChange={(e) => setPrecoGasolina(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm outline-none focus:border-indigo-500"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">Álc. (R$/L)</label>
                <input
                  type="text"
                  value={precoAlcool}
                  onChange={(e) => setPrecoAlcool(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm outline-none focus:border-indigo-500"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={criando}
              className="w-full rounded-xl bg-indigo-600 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 disabled:opacity-60"
            >
              {criando ? 'Criando...' : 'Criar e Abrir Simulador'}
            </button>
          </form>
        </div>
      </div>

      {/* Lista de Viagens */}
      <div className="lg:col-span-8">
        <div className="mb-3 flex items-center justify-between">
          <h1 className="text-lg font-bold text-slate-900">Minhas Viagens ({viagens.length})</h1>
        </div>

        {loading ? (
          <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
            Carregando viagens...
          </div>
        ) : viagens.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">
            Nenhuma viagem cadastrada ainda. Crie sua primeira viagem ao lado para começar a simular.
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            {viagens.map((v) => (
              <div
                key={v.id}
                className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-indigo-200 hover:shadow-md"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="text-base font-bold text-slate-900">{v.titulo}</h3>
                    <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                      <Users className="h-3 w-3" />
                      {v.qtd_viajantes}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-slate-500">
                    Criado por <span className="font-medium text-slate-700">{v.criador_username}</span> ·
                    Gasolina R$ {v.preco_combustivel_padrao} · Álcool R$ {v.preco_alcool_padrao}
                  </p>
                  {v.cidade_origem_nome && <p className="mt-1 text-xs text-slate-600">Origem · {v.cidade_origem_nome}</p>}

                  <div className="mt-4 grid grid-cols-4 gap-2 text-center">
                    <div className="rounded-xl bg-slate-50 p-2">
                      <Plane className="mx-auto h-3.5 w-3.5 text-sky-600" />
                      <div className="mt-0.5 text-xs font-bold text-slate-800">{v.total_deslocamentos}</div>
                      <div className="text-[10px] text-slate-500">Trechos</div>
                    </div>
                    <div className="rounded-xl bg-slate-50 p-2">
                      <Building2 className="mx-auto h-3.5 w-3.5 text-amber-600" />
                      <div className="mt-0.5 text-xs font-bold text-slate-800">{v.total_hospedagens}</div>
                      <div className="text-[10px] text-slate-500">Hotéis</div>
                    </div>
                    <div className="rounded-xl bg-slate-50 p-2">
                      <Camera className="mx-auto h-3.5 w-3.5 text-emerald-600" />
                      <div className="mt-0.5 text-xs font-bold text-slate-800">{v.total_passeios}</div>
                      <div className="text-[10px] text-slate-500">Passeios</div>
                    </div>
                    <div className="rounded-xl bg-slate-50 p-2">
                      <Link2 className="mx-auto h-3.5 w-3.5 text-indigo-600" />
                      <div className="mt-0.5 text-xs font-bold text-slate-800">{v.total_links}</div>
                      <div className="text-[10px] text-slate-500">Links</div>
                    </div>
                  </div>
                </div>

                <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3">
                  <Link
                    to={`/viagens/${v.id}`}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-50 px-3.5 py-1.5 text-xs font-semibold text-indigo-700 transition hover:bg-indigo-600 hover:text-white"
                  >
                    <SlidersHorizontal className="h-3.5 w-3.5" />
                    Abrir Simulador
                  </Link>
                  <button
                    type="button"
                    onClick={() => handleExcluir(v)}
                    className="rounded-lg p-1.5 text-slate-400 transition hover:bg-rose-50 hover:text-rose-600"
                    title="Excluir viagem"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
