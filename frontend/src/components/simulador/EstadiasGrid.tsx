import React from 'react';
import { AlertTriangle, Clock, Droplets, Thermometer } from 'lucide-react';
import { ClimaIcone } from './ClimaIcone';
import type { ClimaEstadia, EstadiaDestino } from '../../types';

interface Props {
  estadias: EstadiaDestino[];
  estadiasClima?: Array<ClimaEstadia | null>;
}

export function EstadiasGrid({ estadias, estadiasClima = [] }: Props) {
  if (!estadias || estadias.length === 0) return null;

  return (
    <div className="mb-4 grid grid-cols-1 gap-3 md:grid-cols-3">
      {estadias.map((est, idx) => {
        const clima = estadiasClima[idx] || null;
        return (
          <div
            key={`${est.cidade_id}-${idx}`}
            className="rounded-2xl border border-indigo-200/80 bg-white p-3.5 shadow-sm"
          >
            <div className="flex items-start justify-between gap-2">
              <h3 className="text-sm font-bold text-slate-900">{est.cidade_nome}</h3>
              <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-indigo-50 px-2 py-0.5 text-xs font-semibold text-indigo-700">
                <Clock className="h-3 w-3" />
                {est.horas_uteis}h ({est.dias_equivalentes}d)
              </span>
            </div>

            <div className="mt-1 text-xs text-slate-500">
              {est.chegada} até {est.saida}
            </div>

            <div className="mt-1.5 text-xs text-slate-700">
              Noites cobertas: <strong>{est.noites_cobertas}/{est.noites_reais}</strong> · Diárias selecionadas:{' '}
              <strong>{est.diarias_selecionadas}</strong>
            </div>

            {clima && (
              <div className="mt-2.5 rounded-xl border border-slate-200/90 bg-slate-50/80 px-2.5 py-2">
                <div className="flex flex-wrap items-center justify-between gap-1.5">
                  <div className="flex items-center gap-1.5">
                    <ClimaIcone icone={clima.resumo_periodo.icone} className="h-4 w-4 shrink-0" />
                    <span
                      className={`rounded-md px-1.5 py-0.5 text-[10px] font-semibold ${
                        clima.tipo === 'previsao'
                          ? 'bg-sky-100 text-sky-800'
                          : 'bg-violet-100 text-violet-800'
                      }`}
                    >
                      {clima.tipo === 'previsao' ? 'Previsão' : 'Média histórica'}
                    </span>
                  </div>
                  {clima.atual && (
                    <span className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-600">
                      <ClimaIcone icone={clima.atual.icone} className="h-3.5 w-3.5" />
                      Agora: <strong>{clima.atual.temp}°C</strong>
                    </span>
                  )}
                </div>

                <div className="mt-1.5 flex flex-wrap items-center gap-2.5 text-xs text-slate-700">
                  {clima.resumo_periodo.temp_min != null && clima.resumo_periodo.temp_max != null && (
                    <span className="inline-flex items-center gap-1">
                      <Thermometer className="h-3.5 w-3.5 text-rose-500" />
                      <strong>{clima.resumo_periodo.temp_min}°</strong> /{' '}
                      <strong>{clima.resumo_periodo.temp_max}°C</strong>
                    </span>
                  )}
                  {clima.resumo_periodo.prob_chuva_max != null && (
                    <span className="inline-flex items-center gap-1 text-sky-700">
                      <Droplets className="h-3.5 w-3.5" />
                      {clima.tipo === 'previsao'
                        ? `Chuva até ${clima.resumo_periodo.prob_chuva_max}%`
                        : `${clima.resumo_periodo.prob_chuva_max}% dias c/ chuva`}
                      {clima.tipo === 'previsao' && clima.resumo_periodo.precipitacao_total_mm != null
                        ? ` (${clima.resumo_periodo.precipitacao_total_mm} mm)`
                        : clima.resumo_periodo.precipitacao_media_mm != null
                        ? ` (~${clima.resumo_periodo.precipitacao_media_mm} mm/dia)`
                        : ''}
                    </span>
                  )}
                  {clima.resumo_periodo.uv_max != null && clima.resumo_periodo.uv_max >= 6 && (
                    <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800">
                      UV {clima.resumo_periodo.uv_max}
                    </span>
                  )}
                </div>

                {clima.alertas_clima.length > 0 && (
                  <div className="mt-1.5 space-y-0.5">
                    {clima.alertas_clima.map((alerta, i) => (
                      <div key={i} className="flex items-start gap-1 text-[11px] font-medium text-amber-800">
                        <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0 text-amber-600" />
                        <span>{alerta}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {est.alertas.length > 0 && (
              <div className="mt-2 space-y-1 border-t border-slate-100 pt-2">
                {est.alertas.map((alerta, i) => (
                  <div key={i} className="flex items-start gap-1.5 text-xs text-rose-600">
                    <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                    <span>{alerta}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
