import { useEffect, useState } from 'react';
import { apiRequest } from '../../lib/api';

interface LocalPrevisto {
  cidade_id: number | null;
  cidade_nome: string;
  motivo: string;
  aviso: string;
}

export function useLocalPrevisto(
  aberto: boolean,
  viagemId: number,
  tipo: 'deslocamento' | 'hospedagem',
  momento: string,
  cidade: string,
  excluirId?: number,
) {
  const [local, setLocal] = useState<LocalPrevisto | null>(null);

  useEffect(() => {
    setLocal(null);
    if (!aberto || !momento) return;
    const controller = new AbortController();
    const params = new URLSearchParams({ tipo, momento, cidade });
    if (excluirId) params.set('excluir_id', String(excluirId));
    const timer = window.setTimeout(() => {
      apiRequest<LocalPrevisto>(`/api/viagens/${viagemId}/local-previsto/?${params}`, { signal: controller.signal })
        .then((resultado) => { if (!controller.signal.aborted) setLocal(resultado); })
        .catch(() => { if (!controller.signal.aborted) setLocal(null); });
    }, 220);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [aberto, viagemId, tipo, momento, cidade, excluirId]);

  return local;
}
