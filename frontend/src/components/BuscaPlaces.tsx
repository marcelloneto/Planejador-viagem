import { useId, useState } from 'react';
import { MapPin, Search } from 'lucide-react';
import { apiRequest } from '../lib/api';

export interface LugarEncontrado {
  id: string;
  nome: string;
  endereco: string;
  cidade_id: number | null;
  cidade_nome: string;
  atribuicoes: Array<{ provider?: string; providerUri?: string }>;
}

interface Props {
  label: string;
  tipo?: 'airport' | 'bus_station' | 'lodging';
  cidadeId?: string;
  consultaInicial?: string;
  onSelecionar: (lugar: LugarEncontrado, termo: string) => void;
  exigirCidade?: boolean;
  localSelecionado?: string;
  onRemover?: () => void;
}

const FILTROS = { airport: 'Somente aeroportos', bus_station: 'Somente rodoviárias', lodging: 'Somente hospedagens' };
const DICAS = {
  airport: 'Busque pela cidade, pelo nome do aeroporto ou pelo código IATA.',
  bus_station: 'Busque pela cidade ou pelo nome da rodoviária.',
  lodging: 'Busque pelo nome do hotel. Selecionar a cidade antes ajuda a refinar o resultado.',
};

export function BuscaPlaces({
  label, tipo, cidadeId, consultaInicial, onSelecionar, exigirCidade, localSelecionado, onRemover,
}: Props) {
  const inputId = useId();
  const [aberta, setAberta] = useState(false);
  const [consulta, setConsulta] = useState('');
  const [filtrarTipo, setFiltrarTipo] = useState(Boolean(tipo));
  const [lugares, setLugares] = useState<LugarEncontrado[] | null>(null);
  const [carregando, setCarregando] = useState(false);
  const [erro, setErro] = useState('');
  const [ultimaConsulta, setUltimaConsulta] = useState('');
  const [termoPesquisado, setTermoPesquisado] = useState('');

  const buscar = async () => {
    const termo = consulta.trim();
    if (termo.length < 3 || carregando) return;
    const query = new URLSearchParams({ q: termo });
    if (tipo && filtrarTipo) query.set('tipo', tipo);
    if (cidadeId) query.set('cidade', cidadeId);
    const parametros = query.toString();
    if (parametros === ultimaConsulta && lugares !== null) return;
    setErro('');
    setLugares(null);
    setCarregando(true);
    try {
      const resposta = await apiRequest<{ resultados: LugarEncontrado[] }>(`/api/lugares/buscar/?${parametros}`);
      setUltimaConsulta(parametros);
      setTermoPesquisado(termo);
      setLugares(resposta.resultados);
    } catch (err) {
      setErro(err instanceof Error ? err.message : 'Falha ao pesquisar no Google Maps.');
    } finally {
      setCarregando(false);
    }
  };

  return (
    <div className="mt-2 space-y-2 text-xs">
      {localSelecionado && (
        <div className="flex flex-wrap items-center gap-2 text-slate-700">
          <MapPin className="h-3.5 w-3.5 text-indigo-600" />
          {localSelecionado}
          {onRemover && <button type="button" onClick={onRemover} className="text-indigo-700 underline">Remover ponto</button>}
        </div>
      )}
      <button type="button" aria-expanded={aberta} onClick={() => {
        if (!aberta && !consulta && consultaInicial) setConsulta(consultaInicial);
        setAberta(!aberta);
      }} className="font-medium text-indigo-700 underline">
        {aberta ? 'Fechar busca' : `Buscar ${label} no Google Maps`}
      </button>
      {aberta && (
        <div className="space-y-2 rounded-lg border border-slate-200 bg-white p-2">
          <label htmlFor={inputId} className="block font-semibold text-slate-700">
            {tipo === 'airport' ? 'Cidade, nome ou IATA' : tipo === 'lodging' ? 'Nome do hotel ou cidade' : 'Nome ou endereço'}
          </label>
          <div className="flex gap-1">
            <input
              id={inputId}
              type="search"
              value={consulta}
              maxLength={180}
              onChange={(e) => setConsulta(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault();
                  buscar();
                }
              }}
              className="min-w-0 flex-1 rounded-lg border border-slate-300 px-2 py-2"
            />
            <button type="button" aria-label="Pesquisar no Google Maps" onClick={buscar}
              disabled={carregando || consulta.trim().length < 3}
              className="rounded-lg bg-indigo-600 px-2.5 text-white disabled:opacity-50">
              <Search className="h-4 w-4" />
            </button>
          </div>
          {tipo && (
            <label className="flex items-center gap-1.5 text-slate-700">
              <input type="checkbox" checked={filtrarTipo} onChange={(e) => setFiltrarTipo(e.target.checked)} />
              {FILTROS[tipo]}
            </label>
          )}
          {tipo && <p className="text-slate-600">{DICAS[tipo]}</p>}
          {carregando && <p role="status">Pesquisando no Google Maps…</p>}
          {erro && <p role="alert" className="text-rose-700">{erro}</p>}
          {lugares?.length === 0 && (
            <p role="status">Nenhum local encontrado. Tente o nome completo ou retire o filtro antes de pesquisar novamente.</p>
          )}
          {lugares && lugares.length > 0 && (
            <div>
              <ul className="divide-y divide-slate-100">
                {lugares.map((lugar) => (
                  <li key={lugar.id} className="py-1">
                    <button type="button" disabled={exigirCidade && !lugar.cidade_id}
                      onClick={() => { onSelecionar(lugar, termoPesquisado); setAberta(false); }}
                      className="w-full rounded-md px-2 py-1.5 text-left hover:bg-indigo-50 disabled:opacity-60">
                      <span className="block font-semibold text-slate-900">{lugar.nome}</span>
                      <span className="block text-slate-600">{lugar.endereco}</span>
                      <span className="block text-slate-600">
                        {lugar.cidade_id ? lugar.cidade_nome : `${lugar.cidade_nome ? lugar.cidade_nome + ' · ' : ''}Selecione ou cadastre a cidade no catálogo`}
                      </span>
                    </button>
                    {lugar.atribuicoes.map((atribuicao, i) => (
                      <span key={i} className="block px-2 text-slate-600">{atribuicao.provider}</span>
                    ))}
                  </li>
                ))}
              </ul>
              <p translate="no" className="mt-1 px-2 text-sm font-semibold text-slate-800">Google Maps</p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
