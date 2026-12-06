import React, { useEffect, useState } from 'react';
import { Link2, Trash2 } from 'lucide-react';
import { Modal } from '../Modal';
import { apiRequest } from '../../lib/api';
import { normalizeDecimalInput } from '../../lib/format';
import type { CategoriaLink, Cidade, LinkSalvo, ViagemCompletaResponse } from '../../types';

interface Props {
  open: boolean;
  onClose: () => void;
  viagemId: number;
  editando: LinkSalvo | null;
  cidades: Cidade[];
  onSaved: (resp: ViagemCompletaResponse) => void;
}

const CATEGORIAS: Array<{ value: CategoriaLink; label: string }> = [
  { value: 'PROMOCAO_VOO', label: 'Promoção / Passagem' },
  { value: 'HOSPEDAGEM', label: 'Hotel / Acomodação' },
  { value: 'PASSEIO_ATRATIVO', label: 'Passeio / Atrativo' },
  { value: 'GASTRONOMIA', label: 'Restaurante / Bar' },
  { value: 'ALUGUEL_CARRO', label: 'Aluguel de Carro' },
  { value: 'ROTEIRO_DICA', label: 'Dica / Artigo / Vídeo' },
];

export function LinkModal({
  open,
  onClose,
  viagemId,
  editando,
  cidades,
  onSaved,
}: Props) {
  const [categoria, setCategoria] = useState<CategoriaLink>('ROTEIRO_DICA');
  const [cidadeId, setCidadeId] = useState('');
  const [titulo, setTitulo] = useState('');
  const [url, setUrl] = useState('');
  const [valorRef, setValorRef] = useState('');
  const [obs, setObs] = useState('');
  const [erro, setErro] = useState('');
  const [salvando, setSalvando] = useState(false);

  useEffect(() => {
    if (!open) return;
    setErro('');
    if (editando) {
      setCategoria(editando.categoria);
      setCidadeId(editando.cidade ? String(editando.cidade) : '');
      setTitulo(editando.titulo);
      setUrl(editando.url);
      setValorRef(editando.valor_referencia || '');
      setObs(editando.observacoes || '');
    } else {
      setCategoria('ROTEIRO_DICA');
      setCidadeId('');
      setTitulo('');
      setUrl('');
      setValorRef('');
      setObs('');
    }
  }, [open, editando]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErro('');
    setSalvando(true);
    try {
      const endpoint = editando
        ? `/api/viagens/${viagemId}/links/${editando.id}/`
        : `/api/viagens/${viagemId}/links/`;
      const resp = await apiRequest<ViagemCompletaResponse>(endpoint, {
        method: editando ? 'PATCH' : 'POST',
        body: {
          categoria,
          cidade: cidadeId ? Number(cidadeId) : null,
          titulo: titulo.trim(),
          url: url.trim(),
          valor_referencia: normalizeDecimalInput(valorRef) || null,
          observacoes: obs.trim(),
        },
      });
      onSaved(resp);
      onClose();
    } catch (err) {
      setErro(err instanceof Error ? err.message : 'Erro ao salvar link.');
    } finally {
      setSalvando(false);
    }
  };

  const handleExcluir = async () => {
    if (!editando) return;
    if (!window.confirm(`Excluir o link "${editando.titulo}"?`)) return;
    setSalvando(true);
    try {
      const resp = await apiRequest<ViagemCompletaResponse>(
        `/api/viagens/${viagemId}/links/${editando.id}/`,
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
          <Link2 className="h-4 w-4 text-indigo-600" />
          {editando ? 'Editar Link' : 'Salvar Link / Promoção'}
        </>
      }
      maxWidthClass="max-w-lg"
    >
      <form onSubmit={handleSubmit} className="space-y-3">
        {erro && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {erro}
          </div>
        )}

        <div className="grid grid-cols-2 gap-2">
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Categoria</label>
            <select
              value={categoria}
              onChange={(e) => setCategoria(e.target.value as CategoriaLink)}
              className="w-full rounded-xl border border-slate-300 bg-white px-2.5 py-2 text-sm"
            >
              {CATEGORIAS.map((c) => (
                <option key={c.value} value={c.value}>
                  {c.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Cidade (Opcional)</label>
            <select
              value={cidadeId}
              onChange={(e) => setCidadeId(e.target.value)}
              className="w-full rounded-xl border border-slate-300 bg-white px-2.5 py-2 text-sm"
            >
              <option value="">Nenhuma</option>
              {cidades.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.nome} - {c.estado}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">Título</label>
          <input
            type="text"
            required
            value={titulo}
            onChange={(e) => setTitulo(e.target.value)}
            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">URL</label>
          <input
            type="url"
            required
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            placeholder="https://..."
            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">Preço Visto (R$ - Opcional)</label>
          <input
            type="text"
            value={valorRef}
            onChange={(e) => setValorRef(e.target.value)}
            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">Observações / Cupom</label>
          <textarea
            rows={2}
            value={obs}
            onChange={(e) => setObs(e.target.value)}
            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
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
              {salvando ? 'Salvando...' : 'Salvar Link'}
            </button>
          </div>
        </div>
      </form>
    </Modal>
  );
}
