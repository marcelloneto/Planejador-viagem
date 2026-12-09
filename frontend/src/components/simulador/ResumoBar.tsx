import React from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowLeft, BedDouble, Camera, FileJson, Receipt, Route, SlidersHorizontal, Users,
} from 'lucide-react';
import { formatBRL } from '../../lib/format';
import type { Simulacao, ViagemResumoLista } from '../../types';

interface ResumoBarProps {
  viagem: ViagemResumoLista;
  simulacao: Simulacao;
  onOpenImportJson: () => void;
  onOpenConfig: () => void;
}

export function ResumoBar({
  viagem,
  simulacao,
  onOpenImportJson,
  onOpenConfig,
}: ResumoBarProps) {
  const r = simulacao.resumo;
  const outros = (
    Math.round(r.custo_total_geral * 100) - Math.round(r.custo_deslocamentos * 100)
    - Math.round(r.custo_hospedagens * 100) - Math.round(r.custo_passeios * 100)
  ) / 100;
  const categorias = [
    { rotulo: 'Trajetos', valor: r.custo_deslocamentos, Icone: Route, cor: 'bg-sky-50 text-sky-800' },
    { rotulo: 'Hospedagem', valor: r.custo_hospedagens, Icone: BedDouble, cor: 'bg-amber-50 text-amber-900' },
    { rotulo: 'Passeios', valor: r.custo_passeios, Icone: Camera, cor: 'bg-violet-50 text-violet-800' },
  ];
  if (outros) categorias.push({ rotulo: 'Outros', valor: outros, Icone: Receipt, cor: 'bg-slate-100 text-slate-700' });

  return (
    <div className="mb-4 rounded-2xl border border-slate-200 bg-white/95 px-4 py-3 shadow-sm backdrop-blur lg:sticky lg:top-[57px] lg:z-20">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <div className="flex min-w-0 flex-[1_1_12rem] items-center gap-2.5">
          <Link
            to="/viagens"
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border border-slate-200 text-slate-500 transition hover:bg-slate-100 hover:text-slate-900"
            title="Voltar às viagens"
            aria-label="Voltar às viagens"
          >
            <ArrowLeft className="h-4 w-4" />
          </Link>
          <div className="min-w-0">
            <h1 className="truncate text-base font-bold text-slate-900" title={viagem.titulo}>
              {viagem.titulo}
            </h1>
            <div className="flex items-center gap-1 text-xs text-slate-500">
              <Users className="h-3 w-3" />
              <span>{viagem.qtd_viajantes} viajante(s)</span>
            </div>
          </div>
        </div>

        <div>
          <div className="mb-0.5 text-[11px] font-medium text-slate-500">Tempo Útil / Trânsito</div>
          <div className="flex flex-wrap gap-1">
            <span className="rounded-md bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-emerald-700">
              {r.tempo_total_util_h}h útil
            </span>
            <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-600">
              {r.tempo_total_transito_h}h transp.
            </span>
          </div>
        </div>

        <div>
          <div className="text-[11px] font-medium text-slate-500">Distância</div>
          <div className="text-sm font-bold text-slate-900">{r.km_total_geral} km</div>
          <div className="text-[10px] text-slate-500">({r.km_carro} km carro)</div>
        </div>

        <div className="ml-auto flex items-center gap-1.5">
          <button
            type="button"
            onClick={onOpenImportJson}
            className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-700 transition hover:bg-emerald-600 hover:text-white"
            title="Importar lote via JSON"
          >
            <FileJson className="h-3.5 w-3.5" />
            <span>JSON</span>
          </button>
          <button
            type="button"
            onClick={onOpenConfig}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-100"
            title="Configurações da viagem"
          >
            <SlidersHorizontal className="h-3.5 w-3.5" />
            <span>Config</span>
          </button>
        </div>
      </div>

      <dl aria-label="Resumo do orçamento"
        className={`mt-3 grid grid-cols-2 gap-2 border-t border-slate-200 pt-3 sm:grid-cols-3 ${outros ? 'lg:grid-cols-6' : 'lg:grid-cols-5'}`}>
        <div className="min-w-0 rounded-lg bg-emerald-50 px-2.5 py-2 text-emerald-900">
          <dt className="text-xs font-medium">Custo total</dt>
          <dd className="mt-0.5 break-words text-base font-extrabold tabular-nums sm:text-lg">{formatBRL(r.custo_total_geral)}</dd>
        </div>
        <div className="min-w-0 rounded-lg bg-indigo-50 px-2.5 py-2 text-indigo-900">
          <dt className="text-xs font-medium">Por pessoa</dt>
          <dd className="mt-0.5 break-words text-base font-bold tabular-nums">{formatBRL(r.custo_por_pessoa)}</dd>
        </div>
        {categorias.map(({ rotulo, valor, Icone, cor }) => (
          <div key={rotulo} className={`min-w-0 rounded-lg px-2.5 py-2 ${cor}`}>
            <dt className="flex items-center gap-1.5 text-xs font-medium">
              <Icone aria-hidden="true" className="h-3.5 w-3.5 shrink-0" /> {rotulo}
            </dt>
            <dd className="mt-0.5 break-words text-base font-bold tabular-nums">{formatBRL(valor)}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
