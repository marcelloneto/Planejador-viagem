import React, { useCallback, useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import {
  AlertCircle,
  Building2,
  Camera,
  ExternalLink,
  Link2,
  MapPin,
  Pencil,
  Plane,
  Plus,
  Star,
} from 'lucide-react';
import { apiRequest } from '../lib/api';
import { extractSafeMapUrl, formatBRL, formatDateBR, formatDateTimeBR, urlGooglePlace, urlRotaGoogle } from '../lib/format';
import { ResumoBar } from '../components/simulador/ResumoBar';
import { EstadiasGrid } from '../components/simulador/EstadiasGrid';
import { Cronograma24h } from '../components/simulador/Cronograma24h';
import { DeslocamentoModal } from '../components/simulador/DeslocamentoModal';
import { HospedagemModal } from '../components/simulador/HospedagemModal';
import { PasseioModal } from '../components/simulador/PasseioModal';
import { LinkModal } from '../components/simulador/LinkModal';
import { ImportarJsonModal } from '../components/simulador/ImportarJsonModal';
import { ConfigViagemModal } from '../components/simulador/ConfigViagemModal';
import { MapaModal } from '../components/simulador/MapaModal';
import { Modal } from '../components/Modal';
import { CompararCenarios } from '../components/simulador/CompararCenarios';
import { ConflitosAgenda, conflitosDaResposta, type ConflitoAgenda } from '../components/simulador/ConflitosAgenda';
import type {
  Aeroporto,
  Cidade,
  ClimaViagemResponse,
  Deslocamento,
  Hospedagem,
  LinkSalvo,
  Passeio,
  Veiculo,
  ViagemCompletaResponse,
} from '../types';

type AbaAtiva = 'deslocamentos' | 'hospedagens' | 'passeios' | 'links';
type AcaoAgenda = {
  url: string;
  method: 'POST' | 'PATCH';
  body: Record<string, number | string | boolean>;
  ajustar: () => void;
};

export function SimuladorPage() {
  const { viagemId } = useParams();
  const idNum = Number(viagemId);

  const [dados, setDados] = useState<ViagemCompletaResponse | null>(null);
  const [clima, setClima] = useState<ClimaViagemResponse | null>(null);
  const [cidades, setCidades] = useState<Cidade[]>([]);
  const adicionarCidadeAoCatalogo = (cidade: Cidade) => {
    setCidades((lista) => [...lista, cidade].sort((a, b) => a.nome.localeCompare(b.nome, 'pt-BR')));
  };
  const [aeroportos, setAeroportos] = useState<Aeroporto[]>([]);
  const [veiculos, setVeiculos] = useState<Veiculo[]>([]);
  const [loading, setLoading] = useState(true);
  const [erro, setErro] = useState('');
  const [sucesso, setSucesso] = useState('');
  const [aba, setAba] = useState<AbaAtiva>('deslocamentos');
  const [agendaOcupada, setAgendaOcupada] = useState(false);
  const [pendencia, setPendencia] = useState<{ acao: AcaoAgenda; conflitos: ConflitoAgenda[] } | null>(null);

  // Modais
  const [modalDeslocamento, setModalDeslocamento] = useState(false);
  const [editDeslocamento, setEditDeslocamento] = useState<Deslocamento | null>(null);

  const [modalHospedagem, setModalHospedagem] = useState(false);
  const [editHospedagem, setEditHospedagem] = useState<Hospedagem | null>(null);

  const [modalPasseio, setModalPasseio] = useState(false);
  const [editPasseio, setEditPasseio] = useState<Passeio | null>(null);

  const [modalLink, setModalLink] = useState(false);
  const [editLink, setEditLink] = useState<LinkSalvo | null>(null);

  const [modalImportar, setModalImportar] = useState(false);
  const [modalConfig, setModalConfig] = useState(false);
  const [mapaAtual, setMapaAtual] = useState<{
    nome: string;
    endereco?: string;
    url: string | null;
    urlExterno?: string;
  } | null>(null);

  const carregarTudo = useCallback(async () => {
    setLoading(true);
    setErro('');
    try {
      const [viagemResp, cidadesResp, aerosResp, veiculosResp] = await Promise.all([
        apiRequest<ViagemCompletaResponse>(`/api/viagens/${idNum}/`),
        apiRequest<Cidade[]>('/api/cidades/'),
        apiRequest<Aeroporto[]>('/api/aeroportos/'),
        apiRequest<Veiculo[]>('/api/veiculos/'),
      ]);
      setDados(viagemResp);
      setCidades(cidadesResp);
      setAeroportos(aerosResp);
      setVeiculos(veiculosResp);
    } catch (err) {
      setErro(err instanceof Error ? err.message : 'Erro ao carregar o simulador.');
    } finally {
      setLoading(false);
    }
  }, [idNum]);

  useEffect(() => {
    if (!Number.isNaN(idNum)) {
      carregarTudo();
    }
  }, [idNum, carregarTudo]);

  const assinaturaEstadias = dados
    ? dados.simulacao.estadias_destinos
        .map((e) => `${e.cidade_id}:${e.chegada}:${e.saida}`)
        .join('|')
    : '';

  useEffect(() => {
    if (Number.isNaN(idNum) || !assinaturaEstadias) {
      setClima(null);
      return;
    }
    let cancelado = false;
    apiRequest<ClimaViagemResponse>(`/api/viagens/${idNum}/clima/`)
      .then((resp) => {
        if (!cancelado) setClima(resp);
      })
      .catch(() => {
        // Clima é informativo e não deve bloquear nem poluir o simulador em caso de falha externa
      });
    return () => {
      cancelado = true;
    };
  }, [idNum, assinaturaEstadias]);

  const notificarSucesso = (msg: string) => {
    setErro('');
    setSucesso(msg);
    window.setTimeout(() => setSucesso((atual) => (atual === msg ? '' : atual)), 4000);
  };

  const atualizarAgenda = async (acao: AcaoAgenda, substituir: number[] = []) => {
    if (agendaOcupada) return;
    setErro('');
    setAgendaOcupada(true);
    try {
      const resp = await apiRequest<ViagemCompletaResponse>(acao.url, {
        method: acao.method,
        body: { ...acao.body, substituir_conflitos: substituir },
      });
      setDados(resp);
      setPendencia(null);
    } catch (err) {
      const conflitos = conflitosDaResposta(err);
      setPendencia(conflitos.length ? { acao, conflitos } : null);
      if (!conflitos.length) setErro(err instanceof Error ? err.message : 'Não foi possível atualizar o roteiro.');
    } finally {
      setAgendaOcupada(false);
    }
  };

  const handleToggle = (
    tipo: 'deslocamento' | 'hospedagem' | 'passeio',
    itemId: number,
    selecionado: boolean
  ) => {
    if (!dados) return;
    atualizarAgenda({
      url: `/api/viagens/${idNum}/toggle/`,
      method: 'POST',
      body: { tipo, id: itemId, selecionado },
      ajustar: () => {
        const trecho = tipo === 'deslocamento' && dados.deslocamentos.find((item) => item.id === itemId);
        const hotel = tipo === 'hospedagem' && dados.hospedagens.find((item) => item.id === itemId);
        if (trecho) {
          setEditDeslocamento({ ...trecho, selecionado: true });
          setModalDeslocamento(true);
        }
        if (hotel) {
          setEditHospedagem({ ...hotel, selecionado: true });
          setModalHospedagem(true);
        }
      },
    });
  };

  const handleDiariasChange = (hotel: Hospedagem, quantidadeDiarias: number) => {
    const qtd = Math.max(1, quantidadeDiarias || 1);
    if (qtd === hotel.quantidade_diarias) return;
    atualizarAgenda({
      url: `/api/viagens/${idNum}/hospedagens/${hotel.id}/`,
      method: 'PATCH',
      body: { quantidade_diarias: qtd },
      ajustar: () => {
        setEditHospedagem({ ...hotel, quantidade_diarias: qtd });
        setModalHospedagem(true);
      },
    });
  };

  const abrirMapa = (h: Hospedagem) => {
    const urlSegura = extractSafeMapUrl(h.url_mapa_embed_efetiva || h.link_mapa_embed);
    if (!urlSegura) {
      setErro(
        'URL de mapa inválida ou não permitida. Use uma URL HTTPS de embed do Google Maps, OpenStreetMap ou Bing Maps.'
      );
      return;
    }
    setMapaAtual({
      nome: h.nome,
      endereco: h.endereco || `${h.cidade_nome} - ${h.cidade_estado}`,
      url: urlSegura,
      urlExterno: h.url_google_maps_externo || undefined,
    });
  };

  if (loading) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-12 text-center text-sm text-slate-500">
        Carregando simulador da viagem...
      </div>
    );
  }

  if (!dados) {
    return (
      <div className="rounded-2xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700">
        {erro || 'Viagem não encontrada.'}
      </div>
    );
  }

  const { viagem, deslocamentos, hospedagens, passeios, links_salvos, simulacao } = dados;

  const tabClass = (key: AbaAtiva) =>
    `flex items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-semibold transition ${
      aba === key
        ? 'bg-indigo-600 text-white shadow-sm'
        : 'bg-white text-slate-600 border border-slate-200 hover:bg-slate-100'
    }`;

  return (
    <div>
      {erro && (
        <div className="mb-3 flex items-center justify-between gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs font-medium text-rose-700">
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{erro}</span>
          </div>
          <button type="button" onClick={() => setErro('')} className="font-bold">
            ✕
          </button>
        </div>
      )}

      {sucesso && (
        <div className="mb-3 flex items-center justify-between gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-700">
          <span>{sucesso}</span>
          <button type="button" onClick={() => setSucesso('')} className="font-bold">
            ✕
          </button>
        </div>
      )}

      <ResumoBar
        viagem={viagem}
        simulacao={simulacao}
        onOpenImportJson={() => setModalImportar(true)}
        onOpenConfig={() => setModalConfig(true)}
      />

      <CompararCenarios key={idNum} viagemId={idNum} />

      {simulacao.avisos_planejamento.length > 0 && (
        <details open className="mb-4 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-950">
          <summary className="cursor-pointer font-semibold">Alertas do planejamento ({simulacao.avisos_planejamento.length})</summary>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            {simulacao.avisos_planejamento.map((aviso, idx) => <li key={idx}>{aviso}</li>)}
          </ul>
        </details>
      )}

      <EstadiasGrid
        estadias={simulacao.estadias_destinos}
        estadiasClima={clima?.estadias_clima}
      />

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {/* Coluna Esquerda: Inventário */}
        <div className="lg:col-span-5">
          <div className="mb-3 flex flex-wrap gap-1.5">
            <button type="button" onClick={() => setAba('deslocamentos')} className={tabClass('deslocamentos')}>
              <Plane className="h-3.5 w-3.5" />
              Trechos ({deslocamentos.length})
            </button>
            <button type="button" onClick={() => setAba('hospedagens')} className={tabClass('hospedagens')}>
              <Building2 className="h-3.5 w-3.5" />
              Hotéis ({hospedagens.length})
            </button>
            <button type="button" onClick={() => setAba('passeios')} className={tabClass('passeios')}>
              <Camera className="h-3.5 w-3.5" />
              Passeios ({passeios.length})
            </button>
            <button type="button" onClick={() => setAba('links')} className={tabClass('links')}>
              <Link2 className="h-3.5 w-3.5" />
              Links ({links_salvos.length})
            </button>
          </div>

          {/* ABA DESLOCAMENTOS */}
          {aba === 'deslocamentos' && (
            <div className="space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500">Trechos cadastrados</span>
                <button
                  type="button"
                  onClick={() => {
                    setEditDeslocamento(null);
                    setModalDeslocamento(true);
                  }}
                  className="inline-flex items-center gap-1 rounded-xl bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Novo Deslocamento
                </button>
              </div>

              {deslocamentos.length === 0 ? (
                <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-6 text-center text-xs text-slate-500">
                  Nenhum deslocamento cadastrado.
                </div>
              ) : (
                deslocamentos.map((d) => {
                  const ehCarro =
                    d.meio_transporte === 'CARRO_PROPRIO' || d.meio_transporte === 'CARRO_ALUGADO';
                  return (
                    <div
                      key={d.id}
                      className={`rounded-2xl border bg-white p-3.5 shadow-sm transition ${
                        d.selecionado
                          ? 'border-indigo-200 border-l-4 border-l-indigo-600'
                          : 'border-slate-200 opacity-55'
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="rounded-md bg-sky-100 px-2 py-0.5 text-[11px] font-semibold text-sky-800">
                              {d.meio_transporte_display}
                            </span>
                            <span className="text-sm font-bold text-slate-900">
                              {d.origem_cidade_nome} → {d.destino_cidade_nome}
                            </span>
                            {parseFloat(d.distancia_km) > 0 && (
                              <span className="rounded-md border border-slate-200 bg-slate-50 px-1.5 py-0.5 text-[11px] text-slate-600">
                                {d.distancia_km} km
                              </span>
                            )}
                          </div>
                          <div className="mt-1 text-xs text-slate-500">
                            Saída: {formatDateTimeBR(d.data_hora_saida)} · Chegada:{' '}
                            {formatDateTimeBR(d.data_hora_chegada)} ({d.duracao_horas}h)
                          </div>
                          {d.companhia_ou_descricao && (
                            <div className="mt-0.5 text-xs text-slate-600">{d.companhia_ou_descricao}</div>
                          )}
                          {(d.origem_place_id || d.destino_place_id) && (
                            <div className="mt-1 flex flex-wrap gap-3 text-xs text-indigo-700">
                              {d.origem_place_id && <a className="underline" target="_blank" rel="noopener noreferrer"
                                href={urlGooglePlace(d.origem_place_id, d.origem_cidade_nome)}>Saída no Google Maps</a>}
                              {d.destino_place_id && <a className="underline" target="_blank" rel="noopener noreferrer"
                                href={urlGooglePlace(d.destino_place_id, d.destino_cidade_nome)}>Chegada no Google Maps</a>}
                              {ehCarro && <a className="underline" target="_blank" rel="noopener noreferrer"
                                href={urlRotaGoogle(
                                  `${d.origem_cidade_nome}, ${d.origem_cidade_estado}`,
                                  `${d.destino_cidade_nome}, ${d.destino_cidade_estado}`,
                                  d.origem_place_id, d.destino_place_id,
                                )}>Ver rota no Google Maps</a>}
                            </div>
                          )}

                          {ehCarro && (
                            <div className="mt-2 flex flex-wrap gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2 py-1 text-[11px]">
                              <span
                                className={
                                  d.tipo_combustivel === 'GASOLINA'
                                    ? 'font-bold text-indigo-700'
                                    : 'text-slate-500'
                                }
                              >
                                Gasolina ({formatBRL(d.preco_gasolina_efetivo)}/L ·{' '}
                                {d.consumo_gasolina_efetivo} km/L):{' '}
                                {formatBRL(d.custo_gasolina_comparativo)}
                              </span>
                              <span className="text-slate-300">|</span>
                              <span
                                className={
                                  d.tipo_combustivel === 'ALCOOL'
                                    ? 'font-bold text-emerald-700'
                                    : 'text-slate-500'
                                }
                              >
                                Álcool ({formatBRL(d.preco_alcool_efetivo)}/L ·{' '}
                                {d.consumo_alcool_efetivo} km/L):{' '}
                                {formatBRL(d.custo_alcool_comparativo)}
                              </span>
                              {parseFloat(d.valor_pedagios) > 0 && (
                                <>
                                  <span className="text-slate-300">|</span>
                                  <span className="text-slate-700">
                                    Pedágios: {formatBRL(d.valor_pedagios)}
                                  </span>
                                </>
                              )}
                            </div>
                          )}
                        </div>

                        <div className="flex shrink-0 flex-col items-end gap-1.5">
                          <div className="text-sm font-bold text-slate-900">{formatBRL(d.custo_total)}</div>
                          <div className="flex items-center gap-2">
                            <button
                              type="button"
                              onClick={() => {
                                setEditDeslocamento(d);
                                setModalDeslocamento(true);
                              }}
                              className="rounded-lg border border-slate-200 p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
                              title="Editar deslocamento"
                            >
                              <Pencil className="h-3.5 w-3.5" />
                            </button>
                            <input
                              type="checkbox"
                              checked={d.selecionado}
                              disabled={agendaOcupada}
                              onChange={(e) => handleToggle('deslocamento', d.id, e.target.checked)}
                              className="h-4 w-4 cursor-pointer rounded border-slate-300 text-indigo-600"
                              title="Ativar / desativar no orçamento"
                            />
                          </div>
                        </div>
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          )}

          {/* ABA HOSPEDAGENS */}
          {aba === 'hospedagens' && (
            <div className="space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500">Opções de estadia</span>
                <button
                  type="button"
                  onClick={() => {
                    setEditHospedagem(null);
                    setModalHospedagem(true);
                  }}
                  className="inline-flex items-center gap-1 rounded-xl bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Nova Hospedagem
                </button>
              </div>

              {hospedagens.length === 0 ? (
                <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-6 text-center text-xs text-slate-500">
                  Nenhuma hospedagem cadastrada.
                </div>
              ) : (
                hospedagens.map((h) => (
                  <div
                    key={h.id}
                    className={`rounded-2xl border bg-white p-3.5 shadow-sm transition ${
                      h.selecionado
                        ? 'border-indigo-200 border-l-4 border-l-indigo-600'
                        : 'border-slate-200 opacity-60'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="inline-flex items-center gap-1 rounded-md bg-amber-100 px-2 py-0.5 text-[11px] font-bold text-amber-900">
                            <Star className="h-3 w-3" />
                            Score: {h.score_atual}/10
                          </span>
                          <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-700">
                            {h.cidade_nome}
                          </span>
                        </div>
                        <div className="mt-1 text-sm font-bold text-slate-900">{h.nome}</div>
                        {h.endereco && (
                          <div className="truncate text-[11px] text-slate-500" title={h.endereco}>
                            <MapPin className="mr-0.5 inline h-3 w-3 text-slate-400" />
                            {h.endereco}
                          </div>
                        )}
                        <div className="text-xs text-slate-500">
                          Nota: {h.avaliacao_publica} · {h.regime_alimentacao_display}
                          {h.distancia_praia_m != null ? ` · Praia: ${h.distancia_praia_m}m` : ''}
                        </div>
                        <div className="mt-0.5 text-xs text-slate-500">
                          {h.data_checkin ? (
                            <span className="font-semibold text-indigo-600">
                              {formatDateBR(h.data_checkin)} a {formatDateBR(h.data_checkout_calculada)}
                            </span>
                          ) : (
                            <span className="rounded bg-rose-50 px-1.5 py-0.5 text-[11px] font-medium text-rose-600">
                              Sem data definida (não contabilizado)
                            </span>
                          )}{' '}
                          · In {(h.horario_checkin || '').slice(0, 5)} / Out{' '}
                          {(h.horario_checkout || '').slice(0, 5)}
                        </div>

                        <div className="mt-2 flex flex-wrap items-center gap-2">
                          <label className="text-xs text-slate-600">Diárias:</label>
                          <input
                            type="number"
                            min={1}
                            key={h.quantidade_diarias}
                            defaultValue={h.quantidade_diarias}
                            disabled={agendaOcupada}
                            aria-label={`Diárias de ${h.nome}`}
                            onBlur={(e) => {
                              const quantidade = parseInt(e.target.value, 10);
                              e.target.value = String(h.quantidade_diarias);
                              if (quantidade > 0) handleDiariasChange(h, quantidade);
                            }}
                            className="w-16 rounded-lg border border-slate-300 px-2 py-0.5 text-xs"
                          />
                          {h.google_place_id ? (
                            <a href={h.url_google_maps_externo} target="_blank" rel="noopener noreferrer"
                              className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50/70 px-2 py-0.5 text-xs font-medium text-indigo-700 hover:bg-indigo-100">
                              <MapPin className="h-3 w-3" aria-hidden="true" /> Google Maps
                            </a>
                          ) : (h.url_mapa_embed_efetiva || h.link_mapa_embed) && (
                            <button
                              type="button"
                              onClick={() => abrirMapa(h)}
                              className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50/70 px-2 py-0.5 text-xs font-medium text-indigo-700 hover:bg-indigo-100"
                            >
                              <MapPin className="h-3 w-3" />
                              Mapa
                            </button>
                          )}
                        </div>
                      </div>

                      <div className="flex shrink-0 flex-col items-end gap-1.5">
                        <div className="text-[11px] text-slate-500">
                          {formatBRL(h.valor_diaria)}/noite
                        </div>
                        <div className="text-sm font-bold text-slate-900">{formatBRL(h.custo_total)}</div>
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => {
                              setEditHospedagem(h);
                              setModalHospedagem(true);
                            }}
                            className="rounded-lg border border-slate-200 p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
                            title="Editar hospedagem"
                          >
                            <Pencil className="h-3.5 w-3.5" />
                          </button>
                          <input
                            type="checkbox"
                            checked={Boolean(h.selecionado && h.data_checkin)}
                            disabled={!h.data_checkin || agendaOcupada}
                            onChange={(e) => handleToggle('hospedagem', h.id, e.target.checked)}
                            title={
                              h.data_checkin
                                ? 'Ativar / desativar no orçamento'
                                : 'Edite o hotel e defina a data de entrada para ativá-lo'
                            }
                            className="h-4 w-4 cursor-pointer rounded border-slate-300 text-indigo-600 disabled:cursor-not-allowed disabled:opacity-40"
                          />
                        </div>
                      </div>
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {/* ABA PASSEIOS */}
          {aba === 'passeios' && (
            <div className="space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500">Atividades e atrativos</span>
                <button
                  type="button"
                  onClick={() => {
                    setEditPasseio(null);
                    setModalPasseio(true);
                  }}
                  className="inline-flex items-center gap-1 rounded-xl bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Novo Passeio
                </button>
              </div>

              {passeios.length === 0 ? (
                <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-6 text-center text-xs text-slate-500">
                  Nenhum passeio cadastrado.
                </div>
              ) : (
                passeios.map((p) => (
                  <div
                    key={p.id}
                    className={`rounded-2xl border bg-white p-3.5 shadow-sm transition ${
                      p.selecionado
                        ? 'border-indigo-200 border-l-4 border-l-indigo-600'
                        : 'border-slate-200 opacity-55'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div>
                        <span className="rounded-md bg-emerald-100 px-2 py-0.5 text-[11px] font-semibold text-emerald-800">
                          {p.cidade_nome}
                        </span>
                        <div className="mt-1 text-sm font-bold text-slate-900">{p.nome}</div>
                        <div className="text-xs text-slate-500">
                          {formatDateTimeBR(p.data_hora_inicio)} ({p.duracao_horas}h)
                        </div>
                      </div>

                      <div className="flex flex-col items-end gap-1.5">
                        <div className="text-sm font-bold text-slate-900">{formatBRL(p.custo_total)}</div>
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => {
                              setEditPasseio(p);
                              setModalPasseio(true);
                            }}
                            className="rounded-lg border border-slate-200 p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
                            title="Editar passeio"
                          >
                            <Pencil className="h-3.5 w-3.5" />
                          </button>
                          <input
                            type="checkbox"
                            checked={p.selecionado}
                            disabled={agendaOcupada}
                            onChange={(e) => handleToggle('passeio', p.id, e.target.checked)}
                            className="h-4 w-4 cursor-pointer rounded border-slate-300 text-indigo-600"
                          />
                        </div>
                      </div>
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {/* ABA LINKS */}
          {aba === 'links' && (
            <div className="space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500">Referências e ofertas</span>
                <button
                  type="button"
                  onClick={() => {
                    setEditLink(null);
                    setModalLink(true);
                  }}
                  className="inline-flex items-center gap-1 rounded-xl bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Salvar Link
                </button>
              </div>

              {links_salvos.length === 0 ? (
                <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-6 text-center text-xs text-slate-500">
                  Nenhum link salvo nesta viagem.
                </div>
              ) : (
                links_salvos.map((lk) => (
                  <div
                    key={lk.id}
                    className="flex items-center justify-between gap-2 rounded-2xl border border-slate-200 bg-white p-3.5 shadow-sm"
                  >
                    <div className="min-w-0">
                      <span className="rounded-md bg-slate-900 px-2 py-0.5 text-[10px] font-semibold text-white">
                        {lk.categoria_display}
                      </span>
                      <a
                        href={lk.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="mt-1 flex items-center gap-1 text-sm font-semibold text-indigo-600 hover:underline"
                      >
                        <span className="truncate">{lk.titulo}</span>
                        <ExternalLink className="h-3 w-3 shrink-0" />
                      </a>
                      {lk.observacoes && <p className="mt-0.5 text-xs text-slate-500">{lk.observacoes}</p>}
                    </div>

                    <div className="flex shrink-0 items-center gap-2">
                      {lk.valor_referencia && (
                        <span className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs font-semibold text-slate-700">
                          {formatBRL(lk.valor_referencia)}
                        </span>
                      )}
                      <button
                        type="button"
                        onClick={() => {
                          setEditLink(lk);
                          setModalLink(true);
                        }}
                        className="rounded-lg border border-slate-200 p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
                        title="Editar link"
                      >
                        <Pencil className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>
          )}
        </div>

        {/* Coluna Direita: Cronograma 24h */}
        <div className="lg:col-span-7">
          <Cronograma24h simulacao={simulacao} gradeClima={clima?.grade_clima} />
        </div>
      </div>

      {/* Modais */}
      {pendencia && (
        <Modal open onClose={() => { if (!agendaOcupada) setPendencia(null); }} title="Resolver sobreposição de datas">
          <ConflitosAgenda conflitos={pendencia.conflitos} ocupado={agendaOcupada}
            onAjustar={() => { pendencia.acao.ajustar(); setPendencia(null); }}
            onSubstituir={(ids) => atualizarAgenda(pendencia.acao, ids)} />
        </Modal>
      )}
      <DeslocamentoModal
        open={modalDeslocamento}
        onClose={() => setModalDeslocamento(false)}
        viagemId={idNum}
        cidadeOrigemViagem={viagem.cidade_origem}
        pontoPartidaId={viagem.origem_place_id}
        sugerirPontoPartida={!deslocamentos.some((trecho) => trecho.selecionado)}
        editando={editDeslocamento}
        cidades={cidades}
        aeroportos={aeroportos}
        onCidadeCriada={adicionarCidadeAoCatalogo}
        veiculos={veiculos}
        onSaved={(resp) => {
          setDados(resp);
          notificarSucesso('Deslocamento atualizado!');
        }}
      />

      <HospedagemModal
        open={modalHospedagem}
        onClose={() => setModalHospedagem(false)}
        viagemId={idNum}
        editando={editHospedagem}
        cidades={cidades}
        onCidadeCriada={adicionarCidadeAoCatalogo}
        onSaved={(resp) => {
          setDados(resp);
          notificarSucesso('Hospedagem atualizada!');
        }}
      />

      <PasseioModal
        open={modalPasseio}
        onClose={() => setModalPasseio(false)}
        viagemId={idNum}
        editando={editPasseio}
        cidades={cidades}
        onSaved={(resp) => {
          setDados(resp);
          notificarSucesso('Passeio atualizado!');
        }}
      />

      <LinkModal
        open={modalLink}
        onClose={() => setModalLink(false)}
        viagemId={idNum}
        editando={editLink}
        cidades={cidades}
        onSaved={(resp) => {
          setDados(resp);
          notificarSucesso('Link atualizado!');
        }}
      />

      <ImportarJsonModal
        open={modalImportar}
        onClose={() => setModalImportar(false)}
        viagemId={idNum}
        onImported={(resp) => {
          setDados(resp);
          const c = resp.contadores;
          if (c) {
            notificarSucesso(
              `Importação concluída: ${c.deslocamento} trecho(s), ${c.hospedagem} hotel(is), ${c.passeio} passeio(s), ${c.link} link(s).`
            );
          }
        }}
      />

      <ConfigViagemModal
        open={modalConfig}
        onClose={() => setModalConfig(false)}
        viagem={viagem}
        cidades={cidades}
        onSaved={(resp) => {
          setDados(resp);
          notificarSucesso('Configurações da viagem salvas!');
        }}
      />

      <MapaModal
        open={Boolean(mapaAtual)}
        onClose={() => setMapaAtual(null)}
        nome={mapaAtual?.nome || ''}
        endereco={mapaAtual?.endereco}
        url={mapaAtual?.url || null}
        urlExterno={mapaAtual?.urlExterno}
      />
    </div>
  );
}
