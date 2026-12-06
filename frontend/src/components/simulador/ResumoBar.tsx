import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, FileJson, SlidersHorizontal, Users } from 'lucide-react';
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

  return (
    <div className="sticky top-[57px] z-20 mb-4 rounded-2xl border border-slate-200 bg-white/95 px-4 py-3 shadow-sm backdrop-blur">
      <div className="grid grid-cols-2 items-center gap-3 md:grid-cols-12">
        <div className="col-span-2 flex items-center gap-2.5 md:col-span-3">
          <Link
            to="/viagens"
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border border-slate-200 text-slate-500 transition hover:bg-slate-100 hover:text-slate-900"
            title="Voltar às viagens"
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

        <div className="md:col-span-2">
          <div className="text-[11px] font-medium text-slate-500">Custo Total</div>
          <div className="text-lg font-extrabold text-emerald-600">
            {formatBRL(r.custo_total_geral)}
          </div>
        </div>

        <div className="md:col-span-2">
          <div className="text-[11px] font-medium text-slate-500">Por Pessoa</div>
          <div className="text-base font-bold text-indigo-600">{formatBRL(r.custo_por_pessoa)}</div>
        </div>

        <div className="md:col-span-2">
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

        <div className="md:col-span-1">
          <div className="text-[11px] font-medium text-slate-500">Distância</div>
          <div className="text-sm font-bold text-slate-900">{r.km_total_geral} km</div>
          <div className="text-[10px] text-slate-500">({r.km_carro} km carro)</div>
        </div>

        <div className="col-span-2 flex items-center justify-end gap-1.5 md:col-span-2">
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
    </div>
  );
}
