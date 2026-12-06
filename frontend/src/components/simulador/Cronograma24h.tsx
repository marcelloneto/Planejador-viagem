import React, { useState } from 'react';
import { Calendar, CloudSun, Droplets, Route, Sunrise, Sunset } from 'lucide-react';
import { ClimaIcone } from './ClimaIcone';
import type { ClimaGradeDia, ClimaHora, Simulacao, SlotHora } from '../../types';

const STATUS_CLASSES: Record<SlotHora['status'], string> = {
  TRANSITO: 'bg-sky-100 text-sky-900 border-l-3 border-sky-600',
  PASSEIO: 'bg-emerald-100 text-emerald-900 border-l-3 border-emerald-600',
  HOSPEDAGEM: 'bg-amber-100 text-amber-900 border-l-3 border-amber-500',
  DISPONIVEL_DESTINO: 'bg-white text-slate-600',
  FORA_VIAGEM: 'bg-slate-50 text-slate-400',
  LIVRE: 'bg-white text-slate-500',
};

function montarTooltipClima(c: ClimaHora): string {
  const partes: string[] = [c.descricao];
  if (c.temp != null) partes.push(`Temp: ${c.temp}°C`);
  if (c.sensacao != null) partes.push(`Sensação: ${c.sensacao}°C`);
  if (c.prob_chuva != null) partes.push(`Chuva: ${c.prob_chuva}% (${c.precipitacao_mm} mm)`);
  if (c.vento_kmh != null) partes.push(`Vento: ${c.vento_kmh} km/h`);
  if (c.nuvens_pct != null) partes.push(`Nuvens: ${c.nuvens_pct}%`);
  if (c.uv_index != null && c.is_day) partes.push(`UV: ${c.uv_index}`);
  return partes.join(' | ');
}

interface Props {
  simulacao: Simulacao;
  gradeClima?: Record<string, ClimaGradeDia>;
}

export function Cronograma24h({ simulacao, gradeClima = {} }: Props) {
  const [mostrarClima, setMostrarClima] = useState(true);
  const d = simulacao.distancias;
  const dias = simulacao.cronograma_dias;
  const temAlgumClima = Object.keys(gradeClima).length > 0;

  return (
    <div className="space-y-3">
      {d && d.km_total_geral > 0 && (
        <div className="rounded-2xl border border-slate-200 bg-white px-4 py-3 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <div className="flex flex-wrap items-center gap-2 text-slate-700">
              <span className="inline-flex items-center gap-1 font-bold text-slate-900">
                <Route className="h-3.5 w-3.5 text-indigo-600" />
                Quilometragem no Período:
              </span>
              <span>
                Ida: <strong>{d.por_periodo.ida} km</strong>
              </span>
              <span className="text-slate-300">|</span>
              <span>
                Internos: <strong>{d.por_periodo.deslocamentos_internos} km</strong>
              </span>
              <span className="text-slate-300">|</span>
              <span>
                Volta: <strong>{d.por_periodo.volta} km</strong>
              </span>
            </div>
            <div className="text-slate-500">
              Média/dia rodado: <strong className="text-slate-800">{d.media_km_por_dia_rodado} km</strong>
            </div>
          </div>

          {d.por_dia.length > 0 && (
            <div className="mt-2 flex flex-wrap gap-1.5">
              {d.por_dia.map((item) => (
                <span
                  key={item.data}
                  className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] text-slate-700"
                >
                  {item.data}: <strong>{item.km} km</strong>
                </span>
              ))}
            </div>
          )}
        </div>
      )}

      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 px-4 py-3">
          <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
            <Calendar className="h-4 w-4 text-indigo-600" />
            Cronograma Dinâmico (24h por dia)
          </h2>
          <div className="flex flex-wrap items-center gap-1.5 text-[11px] font-semibold">
            {temAlgumClima && (
              <button
                type="button"
                onClick={() => setMostrarClima((v) => !v)}
                className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-semibold transition ${
                  mostrarClima
                    ? 'border-sky-300 bg-sky-50 text-sky-800'
                    : 'border-slate-200 bg-white text-slate-500 hover:bg-slate-50'
                }`}
                title="Exibir ou ocultar previsão do tempo na grade"
              >
                <CloudSun className="h-3.5 w-3.5" />
                {mostrarClima ? 'Clima: ON' : 'Clima: OFF'}
              </button>
            )}
            <span className="rounded-md bg-sky-100 px-2 py-0.5 text-sky-800">Trânsito</span>
            <span className="rounded-md bg-emerald-100 px-2 py-0.5 text-emerald-800">Passeio</span>
            <span className="rounded-md bg-amber-100 px-2 py-0.5 text-amber-900">Hotel</span>
            <span className="rounded-md border border-slate-200 bg-white px-2 py-0.5 text-slate-600">
              Livre no destino
            </span>
          </div>
        </div>

        <div className="overflow-x-auto p-3">
          {!dias || dias.length === 0 ? (
            <p className="p-4 text-center text-xs text-slate-500">
              Ative pelo menos um deslocamento ou passeio para visualizar o cronograma de 24 horas.
            </p>
          ) : (
            <div className="flex gap-2">
              {dias.map((dia) => {
                const climaDia = mostrarClima ? gradeClima[dia.data] : undefined;
                return (
                  <div
                    key={dia.data}
                    className="min-w-[184px] flex-1 overflow-hidden rounded-xl border border-slate-200 bg-white"
                  >
                    <div className="border-b border-slate-200 bg-slate-50 px-2 py-1.5 text-center">
                      <div className="text-xs font-bold text-slate-700">
                        {dia.dia_semana} — {dia.data}
                      </div>
                      {climaDia && (
                        <div className="mt-1 flex flex-wrap items-center justify-center gap-1.5 text-[10px] text-slate-600">
                          <span className="inline-flex items-center gap-1 font-semibold">
                            <ClimaIcone icone={climaDia.dia.icone} className="h-3.5 w-3.5" />
                            {climaDia.dia.temp_min != null && climaDia.dia.temp_max != null
                              ? `${Math.round(climaDia.dia.temp_min)}°/${Math.round(climaDia.dia.temp_max)}°`
                              : ''}
                          </span>
                          {climaDia.dia.precipitacao_mm != null && (
                            <span
                              className={`inline-flex items-center gap-0.5 font-semibold ${
                                climaDia.dia.precipitacao_mm > 0 ? 'text-sky-700' : 'text-slate-400'
                              }`}
                              title={
                                climaDia.tipo === 'previsao'
                                  ? `Chuva prevista no dia: ${climaDia.dia.precipitacao_mm} mm`
                                  : `Média histórica de chuva neste dia: ${climaDia.dia.precipitacao_mm} mm`
                              }
                            >
                              <Droplets className="h-3 w-3" />
                              {climaDia.dia.precipitacao_mm} mm
                            </span>
                          )}
                          {climaDia.dia.sunrise && climaDia.dia.sunset && (
                            <span className="inline-flex items-center gap-0.5 text-slate-500">
                              <Sunrise className="h-3 w-3 text-amber-500" />
                              {climaDia.dia.sunrise}
                              <Sunset className="ml-0.5 h-3 w-3 text-orange-500" />
                              {climaDia.dia.sunset}
                            </span>
                          )}
                          {climaDia.tipo === 'historico' && (
                            <span className="rounded bg-violet-100 px-1 text-[9px] font-semibold text-violet-700">
                              Hist.
                            </span>
                          )}
                        </div>
                      )}
                    </div>

                    <div className="divide-y divide-slate-100">
                      {dia.horas.map((h) => {
                        const climaHora = climaDia?.horas?.[h.hora];
                        const baseTitle = `${h.hora} - ${h.titulo} ${h.detalhe}`.trim();
                        const fullTitle = climaHora
                          ? `${baseTitle} — ${montarTooltipClima(climaHora)}`
                          : baseTitle;

                        return (
                          <div
                            key={h.hora}
                            title={fullTitle}
                            className={`flex items-center justify-between gap-1 px-2 py-1 text-[11px] ${STATUS_CLASSES[h.status]}`}
                          >
                            <span className="min-w-0 truncate">
                              <strong className="mr-1">{h.hora}</strong>
                              {h.titulo}
                            </span>

                            {climaHora && climaHora.temp != null && (
                              <span className="flex shrink-0 items-center gap-1 text-[10px] font-medium opacity-90">
                                <ClimaIcone icone={climaHora.icone} className="h-3 w-3" />
                                <span>{Math.round(climaHora.temp)}°</span>
                                {climaHora.prob_chuva != null && climaHora.prob_chuva >= 30 && (
                                  <span className="inline-flex items-center text-sky-700">
                                    <Droplets className="h-2.5 w-2.5" />
                                    {climaHora.prob_chuva}%
                                  </span>
                                )}
                              </span>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
