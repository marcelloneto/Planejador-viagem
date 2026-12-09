import { useEffect, useId, useState } from 'react';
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
const PAUSA_AUTOCOMPLETE_MS = 450;

interface RespostaBusca {
  chave: string;
  lugares?: LugarEncontrado[];
  erro?: string;
}

export function BuscaPlaces({
  label, tipo, cidadeId, consultaInicial, onSelecionar, exigirCidade, localSelecionado, onRemover,
}: Props) {
  const inputId = useId();
  const [aberta, setAberta] = useState(false);
  const [consulta, setConsulta] = useState('');
  const [filtrarTipo, setFiltrarTipo] = useState(Boolean(tipo));
  const [autocomplete, setAutocomplete] = useState(false);
  const [pedidoManual, setPedidoManual] = useState<{ parametros: string; tentativa: number } | null>(null);
  const [resposta, setResposta] = useState<RespostaBusca | null>(null);
  const [indice, setIndice] = useState(-1);

  const termo = consulta.trim();
  const query = new URLSearchParams({ q: termo });
  if (tipo && filtrarTipo) query.set('tipo', tipo);
  if (cidadeId) query.set('cidade', cidadeId);
  const parametros = query.toString();
  const buscaCompleta = pedidoManual?.parametros === parametros;
  const tentativa = buscaCompleta ? pedidoManual.tentativa : 0;
  const sugerindo = autocomplete && !buscaCompleta;
  if (sugerindo && exigirCidade) query.set('tipo', 'cidade');
  const urlAtiva = aberta && termo.length >= 3 && (buscaCompleta || sugerindo)
    ? `/api/lugares/${sugerindo ? 'sugestoes' : 'buscar'}/?${query}`
    : '';
  const chave = urlAtiva ? `${urlAtiva}#${tentativa}` : '';
  const chaveRespondida = resposta?.chave;
  const resultado = chaveRespondida === chave ? resposta : null;
  const lugares = resultado?.lugares;
  const carregando = Boolean(urlAtiva && !resultado);
  const opcoes = lugares?.filter((lugar) => !exigirCidade || lugar.cidade_id) ?? [];

  useEffect(() => {
    if (!urlAtiva || chaveRespondida === chave) return;
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      try {
        const dados = await apiRequest<{ resultados: LugarEncontrado[] }>(urlAtiva, { signal: controller.signal });
        if (!controller.signal.aborted) setResposta({ chave, lugares: dados.resultados });
      } catch (err) {
        if (!controller.signal.aborted) {
          setResposta({ chave, erro: err instanceof Error ? err.message : 'Falha ao pesquisar no Google Maps.' });
        }
      }
    }, sugerindo ? PAUSA_AUTOCOMPLETE_MS : 0);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [chave, chaveRespondida, sugerindo, urlAtiva]);

  const buscar = () => {
    if (termo.length >= 3 && (!buscaCompleta || resultado?.erro)) {
      setIndice(-1);
      setPedidoManual({ parametros, tentativa: tentativa + 1 });
    }
  };

  const fechar = () => {
    setAberta(false);
    setAutocomplete(false);
    setPedidoManual(null);
    setResposta(null);
    setIndice(-1);
  };

  const selecionar = (lugar: LugarEncontrado) => {
    onSelecionar(lugar, termo);
    fechar();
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
        if (aberta) fechar();
        else {
          if (!consulta && consultaInicial) setConsulta(consultaInicial);
          setAberta(true);
        }
      }} className="font-medium text-indigo-700 underline">
        {aberta ? 'Fechar busca' : `Buscar ${label} no Google Maps`}
      </button>
      {aberta && (
        <div className="space-y-2 rounded-lg border border-slate-200 bg-white p-2">
          <label htmlFor={inputId} className="block font-semibold text-slate-700">
            {tipo === 'airport' ? 'Cidade, nome ou IATA' : tipo === 'lodging' ? 'Nome do hotel ou cidade' : 'Nome ou endereço'}
          </label>
          <label className="flex items-center gap-1.5 text-slate-700">
            <input type="checkbox" checked={autocomplete} onChange={(e) => {
              setAutocomplete(e.target.checked);
              setPedidoManual(null);
              setResposta(null);
              setIndice(-1);
            }} />
            Sugerir enquanto digito
          </label>
          <div className="flex gap-1">
            <input
              id={inputId}
              type="search"
              value={consulta}
              maxLength={180}
              autoComplete="off"
              role="combobox"
              aria-expanded={Boolean(lugares?.length)}
              aria-controls={lugares?.length ? `${inputId}-resultados` : undefined}
              aria-autocomplete={autocomplete ? 'list' : 'none'}
              aria-activedescendant={opcoes[indice] ? `${inputId}-${opcoes[indice].id}` : undefined}
              onChange={(e) => {
                setConsulta(e.target.value);
                setPedidoManual(null);
                setIndice(-1);
              }}
              onKeyDown={(e) => {
                if (opcoes.length && (e.key === 'ArrowDown' || e.key === 'ArrowUp')) {
                  e.preventDefault();
                  const passo = e.key === 'ArrowDown' ? 1 : -1;
                  setIndice((atual) => atual === -1 && passo < 0 ? opcoes.length - 1 : (atual + passo + opcoes.length) % opcoes.length);
                } else if (e.key === 'Enter') {
                  e.preventDefault();
                  if (opcoes[indice]) selecionar(opcoes[indice]);
                  else buscar();
                } else if (e.key === 'Escape') {
                  e.stopPropagation();
                  fechar();
                }
              }}
              className="min-w-0 flex-1 rounded-lg border border-slate-300 px-2 py-2"
            />
            <button type="button" aria-label="Fazer busca completa no Google Maps" title="Busca completa" onClick={buscar}
              disabled={termo.length < 3 || (buscaCompleta && !resultado?.erro)}
              className="rounded-lg bg-indigo-600 px-2.5 text-white disabled:opacity-50">
              <Search className="h-4 w-4" />
            </button>
          </div>
          {tipo && (
            <label className="flex items-center gap-1.5 text-slate-700">
              <input type="checkbox" checked={filtrarTipo} onChange={(e) => {
                setFiltrarTipo(e.target.checked);
                setPedidoManual(null);
                setIndice(-1);
              }} />
              {FILTROS[tipo]}
            </label>
          )}
          {tipo && <p className="text-slate-600">{DICAS[tipo]}</p>}
          {autocomplete && termo.length < 3 && <p className="text-slate-600">Digite pelo menos 3 caracteres.</p>}
          {carregando && <p role="status">{sugerindo ? 'Carregando sugestões…' : 'Pesquisando no Google Maps…'}</p>}
          {resultado?.erro && <p role="alert" className="text-rose-700">{resultado.erro}</p>}
          {lugares?.length === 0 && (
            <p role="status">
              {sugerindo ? 'Nenhuma sugestão. Tente o nome completo ou use a lupa para uma busca completa.'
                : 'Nenhum local encontrado. Tente o nome completo ou retire o filtro.'}
            </p>
          )}
          {lugares && lugares.length > 0 && (
            <div>
              <ul id={`${inputId}-resultados`} role="listbox" aria-label="Resultados do Google Maps" className="divide-y divide-slate-100">
                {lugares.map((lugar) => (
                  <li key={lugar.id} role="presentation" className="py-1">
                    <button id={`${inputId}-${lugar.id}`} type="button" role="option"
                      aria-selected={opcoes[indice]?.id === lugar.id} disabled={exigirCidade && !lugar.cidade_id}
                      onClick={() => selecionar(lugar)}
                      className={`w-full rounded-md px-2 py-1.5 text-left hover:bg-indigo-50 disabled:opacity-60 ${opcoes[indice]?.id === lugar.id ? 'bg-indigo-50' : ''}`}>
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
              <p translate="no" className="mt-1 whitespace-nowrap px-2 text-[13px] font-normal text-[#5e5e5e]">Google Maps</p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
