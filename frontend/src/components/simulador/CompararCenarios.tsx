import { useEffect, useState } from 'react';
import { GitCompareArrows } from 'lucide-react';
import { apiRequest } from '../../lib/api';
import { formatBRL } from '../../lib/format';
import type { Simulacao } from '../../types';
import { Modal } from '../Modal';

type Letra = 'A' | 'B';

interface Cenario {
  resumo: Simulacao['resumo'];
  deslocamentos: string[];
  hospedagens: string[];
  passeios: string[];
  avisos: string[];
}

const LETRAS = ['A', 'B'] as const;
const METRICAS = [
  { label: 'Custo total', valor: (c: Cenario) => formatBRL(c.resumo.custo_total_geral) },
  { label: 'Custo por pessoa', valor: (c: Cenario) => formatBRL(c.resumo.custo_por_pessoa) },
  { label: 'Trechos', valor: (c: Cenario) => formatBRL(c.resumo.custo_deslocamentos) },
  { label: 'Hospedagens', valor: (c: Cenario) => formatBRL(c.resumo.custo_hospedagens) },
  { label: 'Passeios', valor: (c: Cenario) => formatBRL(c.resumo.custo_passeios) },
  { label: 'Tempo em trânsito', valor: (c: Cenario) => `${c.resumo.tempo_total_transito_h} h` },
  { label: 'Tempo no destino', valor: (c: Cenario) => `${c.resumo.tempo_total_util_h} h` },
  { label: 'Distância', valor: (c: Cenario) => `${c.resumo.km_total_geral} km` },
];
const GRUPOS = [
  { campo: 'deslocamentos', titulo: 'Trechos' },
  { campo: 'hospedagens', titulo: 'Hospedagens' },
  { campo: 'passeios', titulo: 'Passeios' },
  { campo: 'avisos', titulo: 'Alertas do roteiro' },
] as const;

export function CompararCenarios({ viagemId }: { viagemId: number }) {
  const [aberto, setAberto] = useState(false);
  const [cenarios, setCenarios] = useState<Partial<Record<Letra, Cenario>>>({});
  const [carregando, setCarregando] = useState(true);
  const [salvando, setSalvando] = useState<Letra | null>(null);
  const [erro, setErro] = useState('');
  const endpoint = `/api/viagens/${viagemId}/cenarios/`;

  useEffect(() => {
    if (!aberto) return;
    const controller = new AbortController();
    setErro('');
    setCarregando(true);
    apiRequest<typeof cenarios>(endpoint, { signal: controller.signal })
      .then((resp) => { if (!controller.signal.aborted) setCenarios(resp); })
      .catch((err) => {
        if (!controller.signal.aborted) setErro(err instanceof Error ? err.message : 'Falha ao carregar a comparação.');
      })
      .finally(() => { if (!controller.signal.aborted) setCarregando(false); });
    return () => controller.abort();
  }, [aberto, endpoint]);

  const salvar = async (letra: Letra) => {
    setErro('');
    setSalvando(letra);
    try {
      setCenarios(await apiRequest<typeof cenarios>(`${endpoint}${letra}/`, { method: 'PUT' }));
    } catch (err) {
      setErro(err instanceof Error ? err.message : 'Falha ao salvar a combinação.');
    } finally {
      setSalvando(null);
    }
  };
  const diferenca = cenarios.A && cenarios.B
    ? Math.round((cenarios.B.resumo.custo_total_geral - cenarios.A.resumo.custo_total_geral) * 100) / 100
    : null;

  return (
    <>
      <button type="button" onClick={() => setAberto(true)}
        className="mb-4 inline-flex items-center gap-2 rounded-xl border border-indigo-200 bg-white px-3 py-2 text-sm font-semibold text-indigo-700 hover:bg-indigo-50">
        <GitCompareArrows className="h-4 w-4" /> Comparar combinações A e B
      </button>
      <Modal open={aberto} onClose={() => setAberto(false)} title="Comparar combinações A e B" maxWidthClass="max-w-3xl">
        <p className="mb-3 text-sm text-slate-600">
          Salve os itens ativos em A. Depois, mude a seleção no simulador e salve em B. Os valores se atualizam quando você edita um item salvo.
        </p>
        {erro && <p role="alert" className="mb-3 rounded-lg bg-rose-50 p-3 text-sm text-rose-700">{erro}</p>}
        {carregando ? <p role="status" className="text-sm">Carregando combinações…</p> : (
          <>
            <div className="mb-4 grid grid-cols-2 gap-2">
              {LETRAS.map((letra) => (
                <button key={letra} type="button" disabled={salvando !== null} onClick={() => salvar(letra)}
                  className="rounded-lg border border-indigo-200 bg-indigo-50 px-2 py-2 text-sm font-semibold text-indigo-900 hover:bg-indigo-100 disabled:opacity-50">
                  {salvando === letra ? 'Salvando…' : `${cenarios[letra] ? 'Atualizar' : 'Salvar'} ${letra} com os itens ativos`}
                </button>
              ))}
            </div>
            {diferenca !== null && (
              <p className="mb-3 rounded-lg bg-slate-100 p-3 text-sm font-medium text-slate-900">
                {diferenca === 0
                  ? 'As duas combinações têm o mesmo custo total.'
                  : `A combinação ${diferenca > 0 ? 'A' : 'B'} custa ${formatBRL(Math.abs(diferenca))} a menos.`}
              </p>
            )}
            <table className="w-full table-fixed border-collapse text-left text-sm">
              <thead className="bg-slate-100 text-slate-800">
                <tr>
                  <th scope="col" className="p-2">Indicador</th>
                  <th scope="col" className="p-2">Combinação A</th>
                  <th scope="col" className="p-2">Combinação B</th>
                </tr>
              </thead>
              <tbody>
                {METRICAS.map((metrica) => (
                  <tr key={metrica.label} className="border-b border-slate-200">
                    <th scope="row" className="p-2 font-medium">{metrica.label}</th>
                    {LETRAS.map((letra) => {
                      const cenario = cenarios[letra];
                      return <td key={letra} className="p-2">{cenario ? metrica.valor(cenario) : '—'}</td>;
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              {LETRAS.map((letra) => {
                const cenario = cenarios[letra];
                return (
                  <section key={letra} className="rounded-xl border border-slate-200 p-3 text-sm">
                    <h3 className="mb-2 font-semibold">Itens da combinação {letra}</h3>
                    {!cenario && <p className="text-slate-600">Combinação ainda não salva.</p>}
                    {cenario && GRUPOS.map(({ campo, titulo }) => cenario[campo].length > 0 && (
                      <div key={campo} className="mb-2">
                        <h4 className={campo === 'avisos' ? 'font-semibold text-amber-900' : 'font-medium'}>{titulo}</h4>
                        <ul className="list-disc space-y-0.5 pl-5 text-slate-700">
                          {cenario[campo].map((texto, idx) => <li key={idx}>{texto}</li>)}
                        </ul>
                      </div>
                    ))}
                  </section>
                );
              })}
            </div>
          </>
        )}
      </Modal>
    </>
  );
}
