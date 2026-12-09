import React, { useEffect, useRef, useState } from 'react';
import { AlertTriangle, Clock, Plane, RefreshCw, Sparkles, Trash2 } from 'lucide-react';
import { Modal } from '../Modal';
import { BuscaPlaces, type LugarEncontrado } from '../BuscaPlaces';
import { CidadeBusca } from '../CidadeBusca';
import { ConflitosAgenda, conflitosDaResposta, type ConflitoAgenda } from './ConflitosAgenda';
import { useLocalPrevisto } from './useLocalPrevisto';
import { apiRequest } from '../../lib/api';
import { normalizeDecimalInput, somarMinutosHorarioLocal, toDateTimeLocal } from '../../lib/format';
import type {
  Aeroporto,
  Cidade,
  Deslocamento,
  MeioTransporte,
  TipoCombustivelTrecho,
  Veiculo,
  ViagemCompletaResponse,
} from '../../types';

interface Props {
  open: boolean;
  onClose: () => void;
  viagemId: number;
  cidadeOrigemViagem: number | null;
  pontoPartidaId: string;
  sugerirPontoPartida: boolean;
  editando: Deslocamento | null;
  cidades: Cidade[];
  aeroportos: Aeroporto[];
  onCidadeCriada: (cidade: Cidade) => void;
  veiculos: Veiculo[];
  onSaved: (resp: ViagemCompletaResponse) => void;
}

export function DeslocamentoModal({
  open,
  onClose,
  viagemId,
  cidadeOrigemViagem,
  pontoPartidaId,
  sugerirPontoPartida,
  editando,
  cidades,
  aeroportos,
  onCidadeCriada,
  veiculos,
  onSaved,
}: Props) {
  const [meio, setMeio] = useState<MeioTransporte>('AVIAO');
  const [origemCidade, setOrigemCidade] = useState('');
  const [destinoCidade, setDestinoCidade] = useState('');
  const [origemAero, setOrigemAero] = useState('');
  const [destinoAero, setDestinoAero] = useState('');
  const [origemPlace, setOrigemPlace] = useState<{ id: string; nome: string; cidadeId: number | null } | null>(null);
  const [destinoPlace, setDestinoPlace] = useState<{ id: string; nome: string; cidadeId: number | null } | null>(null);
  const [companhia, setCompanhia] = useState('');
  const [saida, setSaida] = useState('');
  const [chegada, setChegada] = useState('');
  const [valorPassagem, setValorPassagem] = useState('0.00');
  const [taxasExtras, setTaxasExtras] = useState('0.00');
  const [veiculoId, setVeiculoId] = useState('');
  const [tipoCombustivel, setTipoCombustivel] = useState<TipoCombustivelTrecho>('GASOLINA');
  const [distanciaKm, setDistanciaKm] = useState('0.0');
  const [consumoManual, setConsumoManual] = useState('');
  const [precoGasolina, setPrecoGasolina] = useState('');
  const [precoAlcool, setPrecoAlcool] = useState('');
  const [pedagios, setPedagios] = useState('0.00');
  const [diariaAluguel, setDiariaAluguel] = useState('0.00');
  const [diasAluguel, setDiasAluguel] = useState('0');
  const [linkOferta, setLinkOferta] = useState('');
  const [selecionado, setSelecionado] = useState(true);

  const [arquivoIa, setArquivoIa] = useState<File | null>(null);
  const [statusIa, setStatusIa] = useState('');
  const [lendoIa, setLendoIa] = useState(false);

  const [statusRota, setStatusRota] = useState('');
  const [avisoRota, setAvisoRota] = useState('');
  const [duracaoRotaHoras, setDuracaoRotaHoras] = useState<number | null>(null);
  const [calculandoRota, setCalculandoRota] = useState(false);

  const [erro, setErro] = useState('');
  const [salvando, setSalvando] = useState(false);
  const [conflitos, setConflitos] = useState<ConflitoAgenda[]>([]);
  const inputSaida = useRef<HTMLInputElement>(null);
  const formulario = useRef<HTMLFormElement>(null);
  const consultaRotaAtual = useRef<AbortController | null>(null);
  const local = useLocalPrevisto(open, viagemId, 'deslocamento', saida, origemCidade, editando?.id);

  const formatarDuracaoHoras = (horas: number): string => {
    const totalMin = Math.round(horas * 60);
    const h = Math.floor(totalMin / 60);
    const m = totalMin % 60;
    if (h === 0) return `${m}min`;
    if (m === 0) return `${h}h`;
    return `${h}h ${m}min`;
  };

  useEffect(() => {
    if (!open) return;
    setErro('');
    setConflitos([]);
    setStatusIa('');
    setStatusRota('');
    setAvisoRota('');
    setDuracaoRotaHoras(null);
    setCalculandoRota(false);
    setArquivoIa(null);

    if (editando) {
      setMeio(editando.meio_transporte);
      setOrigemCidade(String(editando.origem_cidade));
      setDestinoCidade(String(editando.destino_cidade));
      setOrigemAero(editando.origem_aeroporto ? String(editando.origem_aeroporto) : '');
      setDestinoAero(editando.destino_aeroporto ? String(editando.destino_aeroporto) : '');
      setOrigemPlace(editando.origem_place_id
        ? { id: editando.origem_place_id, nome: 'Ponto de saída vinculado', cidadeId: editando.origem_cidade } : null);
      setDestinoPlace(editando.destino_place_id
        ? { id: editando.destino_place_id, nome: 'Ponto de chegada vinculado', cidadeId: editando.destino_cidade } : null);
      setCompanhia(editando.companhia_ou_descricao || '');
      setSaida(toDateTimeLocal(editando.data_hora_saida));
      setChegada(toDateTimeLocal(editando.data_hora_chegada));
      setValorPassagem(editando.valor_passagem_unitaria || '0.00');
      setTaxasExtras(editando.taxas_extras || '0.00');
      setVeiculoId(editando.veiculo ? String(editando.veiculo) : '');
      setTipoCombustivel(editando.tipo_combustivel || 'GASOLINA');
      setDistanciaKm(editando.distancia_km || '0.0');
      setConsumoManual(editando.consumo_manual_km_l || '');
      setPrecoGasolina(editando.preco_combustivel_litro || '');
      setPrecoAlcool(editando.preco_alcool_litro || '');
      setPedagios(editando.valor_pedagios || '0.00');
      setDiariaAluguel(editando.valor_diaria_aluguel || '0.00');
      setDiasAluguel(String(editando.dias_aluguel ?? 0));
      setLinkOferta(editando.link_oferta || '');
      setSelecionado(editando.selecionado);
    } else {
      setMeio('AVIAO');
      setOrigemCidade(cidadeOrigemViagem?.toString() ?? '');
      setDestinoCidade('');
      setOrigemAero('');
      setDestinoAero('');
      setOrigemPlace(null);
      setDestinoPlace(null);
      setCompanhia('');
      setSaida('');
      setChegada('');
      setValorPassagem('0.00');
      setTaxasExtras('0.00');
      setVeiculoId('');
      setTipoCombustivel('GASOLINA');
      setDistanciaKm('0.0');
      setConsumoManual('');
      setPrecoGasolina('');
      setPrecoAlcool('');
      setPedagios('0.00');
      setDiariaAluguel('0.00');
      setDiasAluguel('0');
      setLinkOferta('');
      setSelecionado(true);
    }
    return () => consultaRotaAtual.current?.abort();
  }, [open, editando, cidadeOrigemViagem]);

  const ehAviao = meio === 'AVIAO';
  const ehPassagem = meio === 'AVIAO' || meio === 'ONIBUS';
  const ehCarro = meio === 'CARRO_PROPRIO' || meio === 'CARRO_ALUGADO';
  const ehAlugado = meio === 'CARRO_ALUGADO';

  const calcularRota = async (forcar: boolean) => {
    consultaRotaAtual.current?.abort();
    setCalculandoRota(false);
    setDuracaoRotaHoras(null);
    setStatusRota('');
    setAvisoRota('');
    if (!origemCidade || !destinoCidade) {
      if (forcar) {
        setAvisoRota('');
        setStatusRota('Selecione origem e destino primeiro.');
      }
      return;
    }
    if (origemCidade === destinoCidade && !origemPlace && !destinoPlace) {
      setStatusRota('');
      setDuracaoRotaHoras(null);
      setAvisoRota('Para calcular um trecho dentro da mesma cidade, selecione um ponto de saída ou de chegada.');
      return;
    }

    const controller = new AbortController();
    consultaRotaAtual.current = controller;
    setCalculandoRota(true);
    setAvisoRota('');
    setStatusRota('Calculando rota...');
    try {
      const params = new URLSearchParams({ origem_id: origemCidade, destino_id: destinoCidade, forcar: forcar ? '1' : '0' });
      if (origemPlace) params.set('origem_place_id', origemPlace.id);
      if (destinoPlace) params.set('destino_place_id', destinoPlace.id);
      const data = await apiRequest<{
        ok: boolean;
        distancia_km: number;
        duracao_horas: number;
        valor_pedagios: number;
        fonte: string;
        pedagios_disponiveis: boolean;
        aviso: string | null;
      }>(`/api/rotas/calcular/?${params}`, {
        signal: controller.signal,
      });
      if (controller.signal.aborted) return;

      setDistanciaKm(String(data.distancia_km));

      const pedagioAtual = parseFloat(normalizeDecimalInput(pedagios)) || 0;
      let pedagioFinal = pedagioAtual;
      if (data.pedagios_disponiveis || pedagioAtual <= 0) {
        setPedagios(String(data.valor_pedagios));
        pedagioFinal = data.valor_pedagios;
      }

      const durH = Number(data.duracao_horas || 0);
      setDuracaoRotaHoras(durH > 0 ? durH : null);

      if (saida && durH > 0) {
        setChegada((atual) => atual > saida ? atual : somarMinutosHorarioLocal(saida, durH * 60));
      }

      const duracaoTxt = durH > 0 ? ` · ~${formatarDuracaoHoras(durH)}` : '';
      setStatusRota(
        `${data.distancia_km} km${duracaoTxt} · Pedágio R$ ${pedagioFinal.toFixed(2)} (${data.fonte})`
      );
      if (data.aviso) {
        setAvisoRota(data.aviso);
      }
    } catch (err) {
      if (controller.signal.aborted) return;
      setAvisoRota(err instanceof Error ? err.message : 'Falha ao calcular rota.');
      setStatusRota('');
    } finally {
      if (!controller.signal.aborted) setCalculandoRota(false);
    }
  };

  const handleExtrairIA = async () => {
    if (!arquivoIa) {
      setStatusIa('Selecione uma imagem primeiro.');
      return;
    }
    setLendoIa(true);
    setStatusIa('Analisando imagem com IA...');

    const camposExistentes: Record<string, string> = {};
    if (origemCidade) camposExistentes.origem_cidade = origemCidade;
    if (destinoCidade) camposExistentes.destino_cidade = destinoCidade;
    if (origemAero) camposExistentes.origem_aeroporto = origemAero;
    if (destinoAero) camposExistentes.destino_aeroporto = destinoAero;
    if (companhia.trim()) camposExistentes.companhia_ou_descricao = companhia.trim();
    if (saida) camposExistentes.data_hora_saida = saida;
    if (chegada) camposExistentes.data_hora_chegada = chegada;
    if (parseFloat(valorPassagem) > 0) camposExistentes.valor_passagem_unitaria = valorPassagem;
    if (parseFloat(taxasExtras) > 0) camposExistentes.taxas_extras = taxasExtras;

    const fd = new FormData();
    fd.append('imagem', arquivoIa);
    fd.append('campos_existentes', JSON.stringify(camposExistentes));

    try {
      const resp = await apiRequest<{ ok: boolean; dados: Record<string, unknown> }>(
        `/api/viagens/${viagemId}/ia/deslocamento/`,
        { method: 'POST', body: fd, isFormData: true }
      );
      const d = resp.dados || {};
      if (typeof d.meio_transporte === 'string') setMeio(d.meio_transporte as MeioTransporte);
      if (d.origem_cidade_id && !origemCidade) setOrigemCidade(String(d.origem_cidade_id));
      if (d.destino_cidade_id && !destinoCidade) setDestinoCidade(String(d.destino_cidade_id));
      if (d.origem_aeroporto_id && !origemAero) setOrigemAero(String(d.origem_aeroporto_id));
      if (d.destino_aeroporto_id && !destinoAero) setDestinoAero(String(d.destino_aeroporto_id));
      if (typeof d.companhia_ou_descricao === 'string' && !companhia.trim()) setCompanhia(d.companhia_ou_descricao);
      if (typeof d.data_hora_saida === 'string' && !saida) setSaida(d.data_hora_saida.slice(0, 16));
      if (typeof d.data_hora_chegada === 'string' && !chegada) setChegada(d.data_hora_chegada.slice(0, 16));
      if (d.valor_passagem_unitaria != null && parseFloat(valorPassagem) <= 0) {
        setValorPassagem(String(d.valor_passagem_unitaria));
      }
      if (d.taxas_extras != null && parseFloat(taxasExtras) <= 0) {
        setTaxasExtras(String(d.taxas_extras));
      }
      setStatusIa('Campos preenchidos! Confira e salve.');
    } catch (err) {
      setStatusIa(err instanceof Error ? err.message : 'Erro na leitura da imagem.');
    } finally {
      setLendoIa(false);
    }
  };

  const salvar = async (substituir: number[] = []) => {
    if (salvando || calculandoRota || !formulario.current?.reportValidity()) return;
    setErro('');
    setConflitos([]);
    setSalvando(true);

    const payload = {
      meio_transporte: meio,
      origem_cidade: Number(origemCidade),
      destino_cidade: Number(destinoCidade),
      origem_aeroporto: origemAero ? Number(origemAero) : null,
      destino_aeroporto: destinoAero ? Number(destinoAero) : null,
      origem_place_id: origemPlace?.id ?? '',
      destino_place_id: destinoPlace?.id ?? '',
      companhia_ou_descricao: companhia.trim(),
      data_hora_saida: saida,
      data_hora_chegada: chegada,
      valor_passagem_unitaria: normalizeDecimalInput(valorPassagem) || '0.00',
      taxas_extras: normalizeDecimalInput(taxasExtras) || '0.00',
      veiculo: veiculoId ? Number(veiculoId) : null,
      tipo_combustivel: tipoCombustivel,
      distancia_km: normalizeDecimalInput(distanciaKm) || '0.0',
      consumo_manual_km_l: normalizeDecimalInput(consumoManual) || null,
      preco_combustivel_litro: normalizeDecimalInput(precoGasolina) || null,
      preco_alcool_litro: normalizeDecimalInput(precoAlcool) || null,
      valor_pedagios: normalizeDecimalInput(pedagios) || '0.00',
      valor_diaria_aluguel: normalizeDecimalInput(diariaAluguel) || '0.00',
      dias_aluguel: Math.max(0, parseInt(diasAluguel, 10) || 0),
      link_oferta: linkOferta.trim(),
      selecionado,
      substituir_conflitos: substituir,
    };

    try {
      const url = editando
        ? `/api/viagens/${viagemId}/deslocamentos/${editando.id}/`
        : `/api/viagens/${viagemId}/deslocamentos/`;
      const resp = await apiRequest<ViagemCompletaResponse>(url, {
        method: editando ? 'PATCH' : 'POST',
        body: payload,
      });
      onSaved(resp);
      onClose();
    } catch (err) {
      const itens = conflitosDaResposta(err);
      if (itens.length) setConflitos(itens);
      else setErro(err instanceof Error ? err.message : 'Erro ao salvar deslocamento.');
    } finally {
      setSalvando(false);
    }
  };

  const limparCalculoRota = () => {
    consultaRotaAtual.current?.abort();
    setCalculandoRota(false);
    setDistanciaKm('0.0');
    setPedagios('0.00');
    setDuracaoRotaHoras(null);
    setStatusRota('');
    setAvisoRota('');
  };

  const aplicarPontoPartida = () => {
    if (!pontoPartidaId || !cidadeOrigemViagem) return;
    setOrigemCidade(String(cidadeOrigemViagem));
    setOrigemAero('');
    setOrigemPlace({ id: pontoPartidaId, nome: 'Ponto de partida da viagem', cidadeId: cidadeOrigemViagem });
    limparCalculoRota();
  };

  const retirarPonto = (lado: 'origem' | 'destino') => {
    (lado === 'origem' ? setOrigemPlace : setDestinoPlace)(null);
    if (ehCarro) limparCalculoRota();
  };

  const alterarCidade = (lado: 'origem' | 'destino', cidade: string, aeroporto?: Aeroporto, lugar?: LugarEncontrado) => {
    const origem = lado === 'origem';
    const anterior = origem ? origemCidade : destinoCidade;
    const setPlace = origem ? setOrigemPlace : setDestinoPlace;
    const setCidade = origem ? setOrigemCidade : setDestinoCidade;
    const setAero = origem ? setOrigemAero : setDestinoAero;
    const pontoAnterior = origem ? origemPlace : destinoPlace;
    const mudouPonto = (lugar && lugar.id !== pontoAnterior?.id) || (aeroporto && pontoAnterior);
    if (cidade !== anterior) {
      setCidade(cidade);
      setAero('');
      if (!lugar) setPlace((ponto) => ponto?.cidadeId ? null : ponto);
    }
    if (ehCarro && (cidade !== anterior || mudouPonto)) limparCalculoRota();
    if (aeroporto) {
      setAero(String(aeroporto.id));
      setPlace(null);
    }
    if (lugar) setPlace({ id: lugar.id, nome: lugar.nome, cidadeId: lugar.cidade_id });
  };

  const alterarSaida = (novaSaida: string) => {
    setSaida(novaSaida);
    if (novaSaida && chegada <= novaSaida) setChegada('');
  };

  const handleExcluir = async () => {
    if (!editando) return;
    if (!window.confirm('Excluir este deslocamento permanentemente?')) return;
    setSalvando(true);
    try {
      const resp = await apiRequest<ViagemCompletaResponse>(
        `/api/viagens/${viagemId}/deslocamentos/${editando.id}/`,
        { method: 'DELETE' }
      );
      onSaved(resp);
      onClose();
    } catch (err) {
      setErro(err instanceof Error ? err.message : 'Erro ao excluir.');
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
          <Plane className="h-4 w-4 text-indigo-600" />
          {editando ? 'Editar Deslocamento' : 'Novo Deslocamento'}
        </>
      }
      maxWidthClass="max-w-3xl"
    >
      <form ref={formulario} onSubmit={(e) => { e.preventDefault(); salvar(); }} className="space-y-4">
        {/* Leitura por IA */}
        <div className="rounded-xl border border-indigo-100 bg-indigo-50/50 p-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <input
                type="file"
                accept="image/*"
                onChange={(e) => setArquivoIa(e.target.files?.[0] || null)}
                className="max-w-[260px] text-xs file:mr-2 file:rounded-lg file:border-0 file:bg-white file:px-2.5 file:py-1 file:text-xs file:font-semibold file:text-indigo-700"
              />
              <button
                type="button"
                onClick={handleExtrairIA}
                disabled={lendoIa}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
              >
                <Sparkles className="h-3.5 w-3.5" />
                {lendoIa ? 'Analisando...' : 'Extrair com IA'}
              </button>
            </div>
            {statusIa && <span className="text-xs font-medium text-indigo-700">{statusIa}</span>}
          </div>
        </div>

        {erro && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {erro}
          </div>
        )}

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Meio de Transporte</label>
            <select
              value={meio}
              onChange={(e) => {
                const novoMeio = e.target.value as MeioTransporte;
                setMeio(novoMeio);
                const virouCarro = !ehCarro && (novoMeio === 'CARRO_PROPRIO' || novoMeio === 'CARRO_ALUGADO');
                const distAtual = parseFloat(normalizeDecimalInput(distanciaKm)) || 0;
                if (!virouCarro) return;
                if (!editando && sugerirPontoPartida && pontoPartidaId && !origemPlace
                  && origemCidade === String(cidadeOrigemViagem)) {
                  aplicarPontoPartida();
                } else if (origemPlace || destinoPlace) {
                  limparCalculoRota();
                } else if (origemCidade && destinoCidade && origemCidade !== destinoCidade && distAtual <= 0) {
                  calcularRota(false);
                }
              }}
              className="w-full rounded-xl border border-slate-300 bg-white px-2.5 py-2 text-sm outline-none focus:border-indigo-500"
            >
              <option value="AVIAO">Avião</option>
              <option value="CARRO_PROPRIO">Carro Próprio</option>
              <option value="CARRO_ALUGADO">Carro Alugado</option>
              <option value="ONIBUS">Ônibus</option>
            </select>
          </div>
          <div>
            <CidadeBusca label="Cidade de saída" cidades={cidades} valor={origemCidade}
              aeroportos={ehAviao ? aeroportos : undefined} onCidadeCriada={onCidadeCriada}
              onSelecionar={(cidade, aeroporto) => alterarCidade('origem', cidade, aeroporto)} />
            <BuscaPlaces
              key={meio} label="ponto de saída" localSelecionado={origemPlace?.nome}
              tipo={ehAviao ? 'airport' : meio === 'ONIBUS' ? 'bus_station' : undefined}
              cidadeId={origemCidade} consultaInicial={cidades.find((c) => String(c.id) === origemCidade)?.nome}
              onSelecionar={(lugar) => alterarCidade('origem', lugar.cidade_id?.toString() ?? origemCidade, undefined, lugar)}
              onRemover={() => retirarPonto('origem')}
            />
            {ehCarro && pontoPartidaId && origemPlace?.id !== pontoPartidaId && (
              <button type="button" onClick={aplicarPontoPartida} className="mt-1 text-xs font-medium text-indigo-700 underline">
                Usar ponto de partida da viagem
              </button>
            )}
          </div>
          <div>
            <CidadeBusca label="Cidade de chegada" cidades={cidades} valor={destinoCidade}
              aeroportos={ehAviao ? aeroportos : undefined} onCidadeCriada={onCidadeCriada}
              onSelecionar={(cidade, aeroporto) => alterarCidade('destino', cidade, aeroporto)} />
            <BuscaPlaces
              key={meio} label="ponto de chegada" localSelecionado={destinoPlace?.nome}
              tipo={ehAviao ? 'airport' : meio === 'ONIBUS' ? 'bus_station' : undefined}
              cidadeId={destinoCidade} consultaInicial={cidades.find((c) => String(c.id) === destinoCidade)?.nome}
              onSelecionar={(lugar) => alterarCidade('destino', lugar.cidade_id?.toString() ?? destinoCidade, undefined, lugar)}
              onRemover={() => retirarPonto('destino')}
            />
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label htmlFor="trecho-saida" className="mb-1 block text-xs font-semibold text-slate-700">Data e hora de saída</label>
            <input
              id="trecho-saida"
              ref={inputSaida}
              type="datetime-local"
              required
              value={saida}
              onChange={(e) => alterarSaida(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500"
            />
          </div>
          <div>
            <label htmlFor="trecho-chegada" className="mb-1 block text-xs font-semibold text-slate-700">Data e hora de chegada</label>
            <input
              id="trecho-chegada"
              type="datetime-local"
              min={somarMinutosHorarioLocal(saida, 1) || undefined}
              disabled={!saida}
              required
              value={saida ? chegada || saida : ''}
              onChange={(e) => setChegada(e.target.value)}
              aria-describedby="trecho-chegada-ajuda"
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500 disabled:bg-slate-100"
            />
            <p id="trecho-chegada-ajuda" className="mt-1 text-xs text-slate-600">
              {saida ? 'Escolha um horário posterior ao da saída.' : 'Informe primeiro a data e hora de saída.'}
            </p>
          </div>
        </div>

        {local && (local.aviso || (!origemCidade && local.cidade_id)) && (
          <div role="status" className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-950">
            {local.aviso || `Cidade sugerida para esta data · ${local.cidade_nome} (${local.motivo})`}
            {local.cidade_id && (
              <button type="button" onClick={() => alterarCidade('origem', String(local.cidade_id))}
                className="ml-2 font-semibold underline">
                Usar {local.cidade_nome}
              </button>
            )}
          </div>
        )}
        <ConflitosAgenda conflitos={conflitos} ocupado={salvando} onSubstituir={salvar}
          onAjustar={() => { setConflitos([]); inputSaida.current?.focus(); }} />

        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">
            Companhia / Voo / Descrição da Rota
          </label>
          <input
            type="text"
            value={companhia}
            onChange={(e) => setCompanhia(e.target.value)}
            placeholder="Ex.: LATAM LA-3677 (direto)"
            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500"
          />
        </div>

        {ehPassagem && (
          <div className="space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-3.5">
            <div className="text-xs font-bold text-indigo-700">Dados de Passagem</div>
            {ehAviao && (
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs text-slate-600">Aeroporto Origem</label>
                  <select
                    value={origemAero}
                    onChange={(e) => setOrigemAero(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                  >
                    <option value="">Opcional</option>
                    {aeroportos.filter((a) => a.cidade === Number(origemCidade) || a.id === Number(origemAero)).map((a) => (
                      <option key={a.id} value={a.id}>
                        {a.codigo_iata} — {a.nome}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs text-slate-600">Aeroporto Destino</label>
                  <select
                    value={destinoAero}
                    onChange={(e) => setDestinoAero(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                  >
                    <option value="">Opcional</option>
                    {aeroportos.filter((a) => a.cidade === Number(destinoCidade) || a.id === Number(destinoAero)).map((a) => (
                      <option key={a.id} value={a.id}>
                        {a.codigo_iata} — {a.nome}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            )}

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="mb-1 block text-xs text-slate-600">Passagem / Pessoa (R$)</label>
                <input
                  type="text"
                  value={valorPassagem}
                  onChange={(e) => setValorPassagem(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs text-slate-600">Taxas / Bagagem (R$)</label>
                <input
                  type="text"
                  value={taxasExtras}
                  onChange={(e) => setTaxasExtras(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                />
              </div>
            </div>
          </div>
        )}

        {ehCarro && (
          <div className="space-y-3 rounded-xl border border-emerald-200 bg-emerald-50/40 p-3.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-bold text-emerald-700">Cálculo Rodoviário</span>
              <div className="flex flex-wrap items-center gap-2">
                {statusRota && <span className="text-xs font-medium text-slate-700">{statusRota}</span>}
                {saida && duracaoRotaHoras && duracaoRotaHoras > 0 && (
                  <button
                    type="button"
                    onClick={() => {
                      const novaChegada = somarMinutosHorarioLocal(saida, duracaoRotaHoras * 60);
                      if (novaChegada) setChegada(novaChegada);
                    }}
                    className="inline-flex items-center gap-1 rounded-lg border border-emerald-300 bg-white px-2 py-1 text-[11px] font-semibold text-emerald-700 hover:bg-emerald-50"
                    title="Preencher Data/Hora Chegada somando a duração estimada à saída"
                  >
                    <Clock className="h-3 w-3" />
                    Aplicar ~{formatarDuracaoHoras(duracaoRotaHoras)} na chegada
                  </button>
                )}
                <button
                  type="button"
                  disabled={calculandoRota}
                  onClick={() => calcularRota(true)}
                  className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-white px-2.5 py-1 text-xs font-semibold text-indigo-700 hover:bg-indigo-50 disabled:opacity-60"
                >
                  <RefreshCw className={`h-3 w-3 ${calculandoRota ? 'animate-spin' : ''}`} />
                  Recalcular Rota / Pedágios
                </button>
              </div>
            </div>

            {avisoRota && (
              <div className="flex items-start gap-2 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                <span>{avisoRota}</span>
              </div>
            )}

            <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
              <div>
                <label className="mb-1 block text-xs text-slate-600">Veículo</label>
                <select
                  value={veiculoId}
                  onChange={(e) => setVeiculoId(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                >
                  <option value="">Padrão (11 km/L)</option>
                  {veiculos
                    .filter((v) => v.ativo)
                    .map((v) => (
                      <option key={v.id} value={v.id}>
                        {v.apelido} ({v.consumo_rodoviario_km_l} km/L)
                      </option>
                    ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs text-slate-600">Combustível Utilizado</label>
                <select
                  value={tipoCombustivel}
                  onChange={(e) => setTipoCombustivel(e.target.value as TipoCombustivelTrecho)}
                  className="w-full rounded-xl border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                >
                  <option value="GASOLINA">Gasolina</option>
                  <option value="ALCOOL">Álcool (Etanol)</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs text-slate-600">Consumo Manual (km/L)</label>
                <input
                  type="text"
                  value={consumoManual}
                  onChange={(e) => setConsumoManual(e.target.value)}
                  placeholder="Opcional"
                  className="w-full rounded-xl border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              <div>
                <label className="mb-1 block text-xs text-slate-600">Distância (km)</label>
                <input
                  type="text"
                  value={distanciaKm}
                  onChange={(e) => setDistanciaKm(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs text-slate-600">Pedágios (R$)</label>
                <input
                  type="text"
                  value={pedagios}
                  onChange={(e) => setPedagios(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs text-slate-600">Gasolina (R$/L)</label>
                <input
                  type="text"
                  value={precoGasolina}
                  onChange={(e) => setPrecoGasolina(e.target.value)}
                  placeholder="Padrão"
                  className="w-full rounded-xl border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs text-slate-600">Álcool (R$/L)</label>
                <input
                  type="text"
                  value={precoAlcool}
                  onChange={(e) => setPrecoAlcool(e.target.value)}
                  placeholder="Padrão"
                  className="w-full rounded-xl border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                />
              </div>
            </div>

            {ehAlugado && (
              <div className="grid grid-cols-2 gap-2 border-t border-emerald-200/70 pt-2">
                <div>
                  <label className="mb-1 block text-xs text-slate-600">Diária Aluguel (R$)</label>
                  <input
                    type="text"
                    value={diariaAluguel}
                    onChange={(e) => setDiariaAluguel(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs text-slate-600">Dias de Aluguel</label>
                  <input
                    type="number"
                    min={0}
                    value={diasAluguel}
                    onChange={(e) => setDiasAluguel(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                  />
                </div>
              </div>
            )}
          </div>
        )}

        <div className="grid grid-cols-1 items-center gap-3 sm:grid-cols-12">
          <div className="sm:col-span-9">
            <label className="mb-1 block text-xs font-semibold text-slate-700">Link da Oferta / Rota</label>
            <input
              type="url"
              value={linkOferta}
              onChange={(e) => setLinkOferta(e.target.value)}
              placeholder="https://..."
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500"
            />
          </div>
          <div className="sm:col-span-3 sm:pt-5">
            <label className="flex items-center gap-2 text-xs font-semibold text-slate-700">
              <input
                type="checkbox"
                checked={selecionado}
                onChange={(e) => setSelecionado(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-indigo-600"
              />
              Ativo no roteiro
            </label>
          </div>
        </div>

        <div className="flex items-center justify-between border-t border-slate-100 pt-3">
          <div>
            {editando && (
              <button
                type="button"
                onClick={handleExcluir}
                className="inline-flex items-center gap-1 rounded-xl px-3 py-2 text-xs font-semibold text-rose-600 hover:bg-rose-50"
              >
                <Trash2 className="h-3.5 w-3.5" />
                Excluir
              </button>
            )}
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={salvando || calculandoRota}
              className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              {salvando ? 'Salvando...' : 'Salvar Deslocamento'}
            </button>
          </div>
        </div>
      </form>
    </Modal>
  );
}
