import React, { useEffect, useRef, useState } from 'react';
import { Building2, ChevronDown, ChevronUp, ExternalLink, MapPin, Sparkles, Trash2 } from 'lucide-react';
import { Modal } from '../Modal';
import { BuscaPlaces, type LugarEncontrado } from '../BuscaPlaces';
import { CidadeBusca } from '../CidadeBusca';
import { ConflitosAgenda, conflitosDaResposta, type ConflitoAgenda } from './ConflitosAgenda';
import { useLocalPrevisto } from './useLocalPrevisto';
import { apiRequest } from '../../lib/api';
import { extractSafeMapUrl, normalizarBusca, normalizeDecimalInput, urlGooglePlace } from '../../lib/format';
import type { Cidade, Hospedagem, RegimeAlimentacao, ViagemCompletaResponse } from '../../types';

interface Props {
  open: boolean;
  onClose: () => void;
  viagemId: number;
  editando: Hospedagem | null;
  cidades: Cidade[];
  onCidadeCriada: (cidade: Cidade) => void;
  onSaved: (resp: ViagemCompletaResponse) => void;
}

export function HospedagemModal({
  open,
  onClose,
  viagemId,
  editando,
  cidades,
  onCidadeCriada,
  onSaved,
}: Props) {
  const [cidadeId, setCidadeId] = useState('');
  const [nome, setNome] = useState('');
  const [endereco, setEndereco] = useState('');
  const [pontoGoogle, setPontoGoogle] = useState<{
    id: string; nome?: string; endereco?: string; cidade_id?: number | null;
  } | null>(null);
  const [dataCheckin, setDataCheckin] = useState('');
  const [valorDiaria, setValorDiaria] = useState('');
  const [qtdDiarias, setQtdDiarias] = useState('1');
  const [taxaLimpeza, setTaxaLimpeza] = useState('0.00');
  const [horaCheckin, setHoraCheckin] = useState('14:00');
  const [horaCheckout, setHoraCheckout] = useState('12:00');
  const [regime, setRegime] = useState<RegimeAlimentacao>('CAFE_MANHA');
  const [distPraia, setDistPraia] = useState('');
  const [distCentro, setDistCentro] = useState('');
  const [avaliacao, setAvaliacao] = useState('8.0');
  const [linkReserva, setLinkReserva] = useState('');
  const [linkMapa, setLinkMapa] = useState('');
  const [observacoes, setObservacoes] = useState('');
  const [selecionado, setSelecionado] = useState(false);

  const [arquivoIa, setArquivoIa] = useState<File | null>(null);
  const [statusIa, setStatusIa] = useState('');
  const [resultadoIa, setResultadoIa] = useState<Record<string, unknown> | null>(null);
  const [lendoIa, setLendoIa] = useState(false);
  const [erro, setErro] = useState('');
  const [salvando, setSalvando] = useState(false);
  const [conflitos, setConflitos] = useState<ConflitoAgenda[]>([]);
  const inputCheckin = useRef<HTMLInputElement>(null);
  const formulario = useRef<HTMLFormElement>(null);
  const local = useLocalPrevisto(
    open, viagemId, 'hospedagem', dataCheckin ? `${dataCheckin}T${horaCheckin || '14:00'}` : '', cidadeId, editando?.id,
  );

  const [mostrarMapaPreview, setMostrarMapaPreview] = useState(true);
  const [previewMapaUrl, setPreviewMapaUrl] = useState<string | null>(null);
  const [linkExternoMapa, setLinkExternoMapa] = useState('');

  useEffect(() => {
    if (!open) return;
    setErro('');
    setConflitos([]);
    setStatusIa('');
    setResultadoIa(null);
    setArquivoIa(null);
    setMostrarMapaPreview(true);
    setPontoGoogle(editando?.google_place_id ? { id: editando.google_place_id, cidade_id: editando.cidade } : null);

    if (editando) {
      setCidadeId(String(editando.cidade));
      setNome(editando.nome);
      setEndereco(editando.endereco || '');
      setDataCheckin(editando.data_checkin || '');
      setValorDiaria(editando.valor_diaria);
      setQtdDiarias(String(editando.quantidade_diarias));
      setTaxaLimpeza(editando.taxa_limpeza_ou_servico || '0.00');
      setHoraCheckin((editando.horario_checkin || '14:00').slice(0, 5));
      setHoraCheckout((editando.horario_checkout || '12:00').slice(0, 5));
      setRegime(editando.regime_alimentacao);
      setDistPraia(editando.distancia_praia_m != null ? String(editando.distancia_praia_m) : '');
      setDistCentro(editando.distancia_centro_m != null ? String(editando.distancia_centro_m) : '');
      setAvaliacao(editando.avaliacao_publica || '8.0');
      setLinkReserva(editando.link_reserva || '');
      setLinkMapa(editando.link_mapa_embed || '');
      setObservacoes(editando.observacoes || '');
      setSelecionado(editando.selecionado);
    } else {
      setCidadeId('');
      setNome('');
      setEndereco('');
      setDataCheckin('');
      setValorDiaria('');
      setQtdDiarias('1');
      setTaxaLimpeza('0.00');
      setHoraCheckin('14:00');
      setHoraCheckout('12:00');
      setRegime('CAFE_MANHA');
      setDistPraia('');
      setDistCentro('');
      setAvaliacao('8.0');
      setLinkReserva('');
      setLinkMapa('');
      setObservacoes('');
      setSelecionado(false);
    }
  }, [open, editando]);

  useEffect(() => {
    if (!open) return;
    const timer = window.setTimeout(() => {
      const cidadeSel = cidades.find((c) => String(c.id) === cidadeId);
      const nomeLimpo = nome.trim();
      const endLimpo = endereco.trim();
      const cidNome = cidadeSel?.nome || '';
      const cidUf = cidadeSel?.estado || '';

      const partes: string[] = [];
      if (nomeLimpo && !endLimpo.toLowerCase().includes(nomeLimpo.toLowerCase())) {
        partes.push(nomeLimpo);
      }
      if (endLimpo) partes.push(endLimpo);
      const atualLower = partes.join(' ').toLowerCase();
      if (cidNome && !atualLower.includes(cidNome.toLowerCase())) {
        partes.push(cidUf ? `${cidNome} - ${cidUf}` : cidNome);
      }
      const query = partes.join(', ');

      setLinkExternoMapa(
        pontoGoogle
          ? urlGooglePlace(pontoGoogle.id, pontoGoogle.nome || query || 'Hospedagem')
          : query ? `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(query)}` : ''
      );

      // 1. Prioriza link_mapa_embed manual válido
      if (linkMapa.trim()) {
        const segura = extractSafeMapUrl(linkMapa);
        setPreviewMapaUrl(segura);
        return;
      }
      if (pontoGoogle) {
        setPreviewMapaUrl(null);
        return;
      }

      // 2. Se estamos editando e nada de endereço/nome/cidade mudou, usa a URL resolvida pelo backend
      if (
        editando &&
        editando.url_mapa_embed_efetiva &&
        editando.nome === nome &&
        (editando.endereco || '') === endereco &&
        String(editando.cidade) === cidadeId
      ) {
        setPreviewMapaUrl(extractSafeMapUrl(editando.url_mapa_embed_efetiva));
        return;
      }

      // 3. Gera preview automático pelo endereço ou nome + cidade
      if (endLimpo || (nomeLimpo && cidNome)) {
        const autoUrl = `https://maps.google.com/maps?q=${encodeURIComponent(query)}&z=15&hl=pt-BR&output=embed`;
        setPreviewMapaUrl(extractSafeMapUrl(autoUrl));
      } else {
        setPreviewMapaUrl(null);
      }
    }, 500);

    return () => window.clearTimeout(timer);
  }, [open, linkMapa, endereco, nome, cidadeId, cidades, editando, pontoGoogle]);

  const selecionarCidade = (id: string) => {
    setCidadeId(id);
    if (pontoGoogle?.cidade_id && id !== String(pontoGoogle.cidade_id)) setPontoGoogle(null);
  };

  const selecionarHotel = (lugar: LugarEncontrado, termoDigitado: string) => {
    setPontoGoogle(lugar);
    if (lugar.cidade_id) setCidadeId(String(lugar.cidade_id));
    const cidadeEncontrada = cidades.find((cidade) => cidade.id === lugar.cidade_id);
    const termo = normalizarBusca(termoDigitado);
    if (!nome.trim() && !['hotel', 'hoteis', 'pousada', normalizarBusca(cidadeEncontrada?.nome ?? '')].includes(termo)) {
      setNome(termoDigitado.slice(0, 150));
    }
  };

  const handleExtrairIA = async () => {
    if (!arquivoIa) {
      setStatusIa('Selecione uma imagem primeiro.');
      return;
    }
    setLendoIa(true);
    setResultadoIa(null);
    setStatusIa('Analisando imagem com IA...');

    const camposExistentes: Record<string, string> = {};
    if (nome.trim()) camposExistentes.nome = nome.trim();
    if (endereco.trim()) camposExistentes.endereco = endereco.trim();
    if (dataCheckin) camposExistentes.data_checkin = dataCheckin;
    if (valorDiaria.trim()) camposExistentes.valor_diaria = valorDiaria.trim();
    const cidadeSel = cidades.find((c) => String(c.id) === cidadeId);
    if (cidadeSel) camposExistentes.cidade_nome = cidadeSel.nome;

    const fd = new FormData();
    fd.append('imagem', arquivoIa);
    fd.append('campos_existentes', JSON.stringify(camposExistentes));

    try {
      const resp = await apiRequest<{ ok: boolean; dados: Record<string, unknown> }>(
        `/api/viagens/${viagemId}/ia/hospedagem/`,
        { method: 'POST', body: fd, isFormData: true }
      );
      const d = resp.dados || {};
      setResultadoIa(d);
      let preenchidos = 0;

      if (typeof d.nome === 'string' && d.nome.trim() && !nome.trim()) {
        setNome(d.nome);
        preenchidos++;
      }
      if (d.cidade_id && !cidadeId) {
        setCidadeId(String(d.cidade_id));
        preenchidos++;
      }
      if (typeof d.endereco === 'string' && d.endereco.trim() && !endereco.trim()) {
        setEndereco(d.endereco);
        preenchidos++;
      }
      if (typeof d.data_checkin === 'string' && d.data_checkin.trim() && !dataCheckin) {
        setDataCheckin(d.data_checkin);
        preenchidos++;
      }
      if (d.valor_diaria != null && !valorDiaria.trim()) {
        setValorDiaria(String(d.valor_diaria));
        preenchidos++;
      }
      if (d.quantidade_diarias != null) {
        setQtdDiarias(String(d.quantidade_diarias));
        preenchidos++;
      }
      if (d.taxa_limpeza_ou_servico != null && (parseFloat(normalizeDecimalInput(taxaLimpeza)) || 0) <= 0) {
        setTaxaLimpeza(String(d.taxa_limpeza_ou_servico));
        preenchidos++;
      }
      if (typeof d.regime_alimentacao === 'string' && d.regime_alimentacao.trim()) {
        setRegime(d.regime_alimentacao as RegimeAlimentacao);
        preenchidos++;
      }
      if (d.avaliacao_publica != null) {
        setAvaliacao(String(d.avaliacao_publica));
        preenchidos++;
      }
      if (typeof d.observacoes === 'string' && d.observacoes.trim()) {
        setObservacoes((prev) => (prev ? `${prev}\n${d.observacoes}` : String(d.observacoes)));
        preenchidos++;
      }

      if (preenchidos === 0) {
        setStatusIa('Nenhum dado novo identificado neste print. Tente outra imagem ou preencha manualmente.');
      } else {
        setStatusIa(`${preenchidos} campo(s) preenchido(s)! Confira e salve.`);
      }
    } catch (err) {
      setStatusIa(err instanceof Error ? err.message : 'Falha na leitura da imagem.');
    } finally {
      setLendoIa(false);
    }
  };

  const salvar = async (substituir: number[] = []) => {
    if (salvando || !formulario.current?.reportValidity()) return;
    setErro('');
    setConflitos([]);
    setSalvando(true);

    const payload = {
      cidade: Number(cidadeId),
      nome: nome.trim(),
      endereco: endereco.trim(),
      google_place_id: pontoGoogle?.id ?? '',
      data_checkin: dataCheckin || null,
      valor_diaria: normalizeDecimalInput(valorDiaria) || '0.00',
      quantidade_diarias: Math.max(1, parseInt(qtdDiarias, 10) || 1),
      taxa_limpeza_ou_servico: normalizeDecimalInput(taxaLimpeza) || '0.00',
      horario_checkin: horaCheckin || '14:00',
      horario_checkout: horaCheckout || '12:00',
      regime_alimentacao: regime,
      distancia_praia_m: distPraia.trim() !== '' ? Number(distPraia) : null,
      distancia_centro_m: distCentro.trim() !== '' ? Number(distCentro) : null,
      avaliacao_publica: normalizeDecimalInput(avaliacao) || '8.0',
      link_reserva: linkReserva.trim(),
      link_mapa_embed: linkMapa.trim(),
      observacoes: observacoes.trim(),
      selecionado: Boolean(dataCheckin) && selecionado,
      substituir_conflitos: substituir,
    };

    try {
      const url = editando
        ? `/api/viagens/${viagemId}/hospedagens/${editando.id}/`
        : `/api/viagens/${viagemId}/hospedagens/`;
      const resp = await apiRequest<ViagemCompletaResponse>(url, {
        method: editando ? 'PATCH' : 'POST',
        body: payload,
      });
      onSaved(resp);
      onClose();
    } catch (err) {
      const itens = conflitosDaResposta(err);
      if (itens.length) setConflitos(itens);
      else setErro(err instanceof Error ? err.message : 'Erro ao salvar hospedagem.');
    } finally {
      setSalvando(false);
    }
  };

  const handleExcluir = async () => {
    if (!editando) return;
    if (!window.confirm(`Excluir a hospedagem "${editando.nome}"?`)) return;
    setSalvando(true);
    try {
      const resp = await apiRequest<ViagemCompletaResponse>(
        `/api/viagens/${viagemId}/hospedagens/${editando.id}/`,
        { method: 'DELETE' }
      );
      onSaved(resp);
      onClose();
    } catch (err) {
      setErro(err instanceof Error ? err.message : 'Erro ao excluir hospedagem.');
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
          <Building2 className="h-4 w-4 text-amber-600" />
          {editando ? `Editar Hospedagem` : 'Nova Hospedagem'}
        </>
      }
      maxWidthClass="max-w-3xl"
    >
      <form ref={formulario} onSubmit={(e) => { e.preventDefault(); salvar(); }} className="space-y-4">
        {local?.aviso && (
          <div role="status" className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-950">
            {local.aviso}
          </div>
        )}
        <ConflitosAgenda conflitos={conflitos} ocupado={salvando} onSubstituir={salvar}
          onAjustar={() => { setConflitos([]); inputCheckin.current?.focus(); }} />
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
          {resultadoIa && (
            <details className="mt-2 rounded-lg border border-indigo-200/80 bg-white px-2.5 py-1.5 text-xs">
              <summary className="cursor-pointer font-semibold text-slate-700">
                Ver resultado da leitura IA
                {typeof resultadoIa.resumo_leitura === 'string' && resultadoIa.resumo_leitura
                  ? ` — ${resultadoIa.resumo_leitura}`
                  : ''}
              </summary>
              <pre className="mt-1.5 max-h-44 overflow-auto rounded bg-slate-900 p-2 font-mono text-[11px] text-emerald-300">
                {JSON.stringify(resultadoIa, null, 2)}
              </pre>
            </details>
          )}
        </div>

        {erro && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {erro}
          </div>
        )}

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-12">
          <div className="sm:col-span-4">
            <CidadeBusca label="Cidade da hospedagem" cidades={cidades} valor={cidadeId}
              onSelecionar={selecionarCidade} onCidadeCriada={onCidadeCriada} />
            <BuscaPlaces label="cidade" exigirCidade onSelecionar={(lugar) => selecionarCidade(String(lugar.cidade_id))} />
          </div>
          <div className="sm:col-span-8">
            <label htmlFor="nome-hospedagem" className="mb-1 block text-xs font-semibold text-slate-700">Nome do hotel ou acomodação</label>
            <input
              id="nome-hospedagem"
              type="text"
              required
              maxLength={150}
              value={nome}
              onChange={(e) => setNome(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <BuscaPlaces label="hotel" tipo="lodging" cidadeId={cidadeId} consultaInicial={nome}
              localSelecionado={pontoGoogle ? pontoGoogle.nome || 'Hotel vinculado ao Google Maps' : undefined}
              onSelecionar={selecionarHotel} onRemover={() => setPontoGoogle(null)} />
            {pontoGoogle?.endereco && <p className="mt-1 text-xs text-slate-600">{pontoGoogle.endereco}</p>}
            {pontoGoogle?.cidade_id === null && (
              <p role="status" className="mt-1 text-xs text-amber-800">Confirme a cidade da hospedagem no catálogo.</p>
            )}
            {pontoGoogle && linkExternoMapa && (
              <a href={linkExternoMapa} target="_blank" rel="noopener noreferrer"
                className="mt-1 inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:underline">
                <ExternalLink className="h-3 w-3" aria-hidden="true" /> Abrir no Google Maps
              </a>
            )}
          </div>
        </div>

        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">Endereço</label>
          <input
            type="text"
            value={endereco}
            onChange={(e) => setEndereco(e.target.value)}
            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Check-in (Data)</label>
            <input
              ref={inputCheckin}
              type="date"
              value={dataCheckin}
              onChange={(e) => setDataCheckin(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Diária (R$)</label>
            <input
              type="text"
              required
              value={valorDiaria}
              onChange={(e) => setValorDiaria(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Diárias</label>
            <input
              type="number"
              min={1}
              value={qtdDiarias}
              onChange={(e) => setQtdDiarias(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Taxa Limp. (R$)</label>
            <input
              type="text"
              value={taxaLimpeza}
              onChange={(e) => setTaxaLimpeza(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">In / Out</label>
            <div className="flex gap-1">
              <input
                type="time"
                value={horaCheckin}
                onChange={(e) => setHoraCheckin(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-1.5 py-2 text-xs"
              />
              <input
                type="time"
                value={horaCheckout}
                onChange={(e) => setHoraCheckout(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-1.5 py-2 text-xs"
              />
            </div>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Regime</label>
            <select
              value={regime}
              onChange={(e) => setRegime(e.target.value as RegimeAlimentacao)}
              className="w-full rounded-xl border border-slate-300 bg-white px-2.5 py-2 text-sm"
            >
              <option value="NENHUM">Sem alimentação</option>
              <option value="CAFE_MANHA">Café da Manhã</option>
              <option value="MEIA_PENSAO">Meia-Pensão</option>
              <option value="PENSAO_COMPLETA">Pensão Completa</option>
              <option value="ALL_INCLUSIVE">All Inclusive</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Dist. Praia (m)</label>
            <input
              type="number"
              min={0}
              value={distPraia}
              onChange={(e) => setDistPraia(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Dist. Centro (m)</label>
            <input
              type="number"
              min={0}
              value={distCentro}
              onChange={(e) => setDistCentro(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Nota (0-10)</label>
            <input
              type="text"
              value={avaliacao}
              onChange={(e) => setAvaliacao(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Link da Reserva</label>
            <input
              type="url"
              value={linkReserva}
              onChange={(e) => setLinkReserva(e.target.value)}
              placeholder="https://..."
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">
              URL / Embed do Mapa <span className="font-normal text-slate-400">(opcional — gerado pelo endereço)</span>
            </label>
            <input
              type="text"
              value={linkMapa}
              onChange={(e) => setLinkMapa(e.target.value)}
              placeholder="Automático pelo endereço ou cole URL/iframe"
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </div>

        {previewMapaUrl && (
          <div className="overflow-hidden rounded-xl border border-slate-200 bg-slate-50">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 px-3 py-2">
              <button
                type="button"
                onClick={() => setMostrarMapaPreview((v) => !v)}
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-700 hover:text-indigo-700"
              >
                <MapPin className="h-3.5 w-3.5 text-indigo-600" />
                <span>Localização no Google Maps</span>
                {mostrarMapaPreview ? (
                  <ChevronUp className="h-3.5 w-3.5 text-slate-400" />
                ) : (
                  <ChevronDown className="h-3.5 w-3.5 text-slate-400" />
                )}
              </button>
              {linkExternoMapa && (
                <a
                  href={linkExternoMapa}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:underline"
                >
                  <ExternalLink className="h-3 w-3" />
                  Abrir no Google Maps
                </a>
              )}
            </div>
            {mostrarMapaPreview && (
              <iframe
                src={previewMapaUrl}
                title={`Mapa de ${nome || 'Hospedagem'}`}
                className="h-[240px] w-full border-0"
                loading="lazy"
                referrerPolicy="no-referrer-when-downgrade"
                allowFullScreen
              />
            )}
          </div>
        )}

        <div className="grid grid-cols-1 items-center gap-3 sm:grid-cols-12">
          <div className="sm:col-span-9">
            <label className="mb-1 block text-xs font-semibold text-slate-700">Observações</label>
            <textarea
              rows={2}
              value={observacoes}
              onChange={(e) => setObservacoes(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="sm:col-span-3 sm:pt-4">
            <label className="flex items-center gap-2 text-xs font-semibold text-slate-700">
              <input
                type="checkbox"
                checked={selecionado}
                disabled={!dataCheckin}
                onChange={(e) => setSelecionado(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-indigo-600 disabled:opacity-40"
              />
              <span>Selecionar agora</span>
            </label>
            {!dataCheckin && (
              <p className="mt-1 text-[10px] text-slate-400">Defina o check-in para ativar</p>
            )}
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
              disabled={salvando}
              className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              {salvando ? 'Salvando...' : 'Salvar Hospedagem'}
            </button>
          </div>
        </div>
      </form>
    </Modal>
  );
}
