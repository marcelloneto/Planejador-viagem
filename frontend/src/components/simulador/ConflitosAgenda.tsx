import { AlertTriangle } from 'lucide-react';
import { ApiError } from '../../lib/api';

export interface ConflitoAgenda {
  id: number;
  titulo: string;
  inicio: string;
  fim: string;
}

export function conflitosDaResposta(erro: unknown): ConflitoAgenda[] {
  if (!(erro instanceof ApiError) || erro.status !== 409 || !erro.data) return [];
  const resposta = erro.data as { codigo?: string; conflitos?: ConflitoAgenda[] };
  return resposta.codigo === 'sobreposicao_agenda' && Array.isArray(resposta.conflitos)
    ? resposta.conflitos
    : [];
}

interface Props {
  conflitos: ConflitoAgenda[];
  onAjustar: () => void;
  onSubstituir: (ids: number[]) => void;
  ocupado?: boolean;
}

export function ConflitosAgenda({ conflitos, onAjustar, onSubstituir, ocupado }: Props) {
  if (!conflitos.length) return null;
  return (
    <section role="alert" className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950">
      <p className="flex items-center gap-2 font-semibold">
        <AlertTriangle className="h-4 w-4 shrink-0" />
        Há itens ativos que se sobrepõem a este período
      </p>
      <ul className="my-2 list-disc space-y-1 pl-5">
        {conflitos.map((item) => (
          <li key={item.id}>
            {item.titulo} · {item.inicio} a {item.fim}
          </li>
        ))}
      </ul>
      <div className="mt-3 flex flex-wrap gap-2">
        <button type="button" disabled={ocupado} onClick={onAjustar}
          className="rounded-lg border border-amber-300 bg-white px-3 py-2 font-semibold">
          Ajustar datas ou horários
        </button>
        <button type="button" disabled={ocupado} onClick={() => onSubstituir(conflitos.map((item) => item.id))}
          className="rounded-lg bg-amber-900 px-3 py-2 font-semibold text-white disabled:opacity-60">
          Desativar conflitantes e manter este ativo
        </button>
      </div>
    </section>
  );
}
