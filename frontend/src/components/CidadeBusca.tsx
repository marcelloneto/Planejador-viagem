import { useEffect, useId, useRef, useState } from 'react';
import { MapPin, Plane, Search } from 'lucide-react';
import { apiRequest } from '../lib/api';
import { normalizarBusca } from '../lib/format';
import type { Aeroporto, Cidade } from '../types';

interface Props {
  label: string;
  cidades: Cidade[];
  aeroportos?: Aeroporto[];
  valor: string;
  onSelecionar: (cidadeId: string, aeroporto?: Aeroporto) => void;
  onCidadeCriada?: (cidade: Cidade) => void;
}

export function CidadeBusca({ label, cidades, aeroportos, valor, onSelecionar, onCidadeCriada }: Props) {
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const [aberto, setAberto] = useState(false);
  const [consulta, setConsulta] = useState('');
  const [indice, setIndice] = useState(0);
  const [cadastrando, setCadastrando] = useState(false);
  const [nome, setNome] = useState('');
  const [estado, setEstado] = useState('');
  const [pais, setPais] = useState('Brasil');
  const [erro, setErro] = useState('');
  const [salvando, setSalvando] = useState(false);

  const selecionada = cidades.find((cidade) => String(cidade.id) === valor);
  const rotuloSelecionado = selecionada ? `${selecionada.nome} · ${selecionada.estado}` : '';
  const termos = normalizarBusca(consulta).split(' ').filter(Boolean);
  const corresponde = (texto: string) => {
    const alvo = normalizarBusca(texto);
    return termos.every((termo) => alvo.includes(termo));
  };
  const opcoes = [
    ...cidades.filter((cidade) => corresponde(`${cidade.nome} ${cidade.estado} ${cidade.pais}`)).map((cidade) => ({
      chave: `cidade-${cidade.id}`, cidadeId: String(cidade.id), titulo: `${cidade.nome} · ${cidade.estado}`,
      detalhe: cidade.pais, aeroporto: undefined,
    })),
    ...(termos.length ? aeroportos ?? [] : []).filter((aeroporto) => (
      corresponde(`${aeroporto.codigo_iata} ${aeroporto.nome} ${aeroporto.cidade_nome} ${aeroporto.cidade_estado}`)
    )).map((aeroporto) => ({
      chave: `aeroporto-${aeroporto.id}`, cidadeId: String(aeroporto.cidade),
      titulo: `${aeroporto.codigo_iata} · ${aeroporto.nome}`,
      detalhe: `${aeroporto.cidade_nome} · ${aeroporto.cidade_estado}`, aeroporto,
    })),
  ].slice(0, 8);

  useEffect(() => {
    input.current?.setCustomValidity(valor ? '' : 'Selecione uma cidade no catálogo.');
  }, [valor]);

  const escolher = (opcao: (typeof opcoes)[number]) => {
    onSelecionar(opcao.cidadeId, opcao.aeroporto);
    setAberto(false);
    setConsulta('');
  };

  const abrirBusca = () => {
    setAberto(true);
    setConsulta(rotuloSelecionado);
    setIndice(0);
    input.current?.select();
  };

  const criarCidade = async () => {
    if (!onCidadeCriada || salvando || !nome.trim() || !estado.trim() || !pais.trim()) return;
    setErro('');
    setSalvando(true);
    try {
      const cidade = await apiRequest<Cidade>('/api/cidades/', {
        method: 'POST', body: { nome: nome.trim(), estado: estado.trim(), pais: pais.trim() },
      });
      onCidadeCriada(cidade);
      onSelecionar(String(cidade.id));
      setCadastrando(false);
      setAberto(false);
      setConsulta('');
    } catch (err) {
      setErro(err instanceof Error ? err.message : 'Não foi possível cadastrar a cidade.');
    } finally {
      setSalvando(false);
    }
  };

  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-xs font-semibold text-slate-700">{label}</label>
      <div className="relative" onBlur={(e) => { if (!e.currentTarget.contains(e.relatedTarget)) setAberto(false); }}>
        <Search aria-hidden="true" className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
        <input
          id={id}
          ref={input}
          role="combobox"
          aria-autocomplete="list"
          aria-expanded={aberto}
          aria-controls={aberto ? `${id}-opcoes` : undefined}
          aria-activedescendant={aberto && opcoes[indice] ? `${id}-${opcoes[indice].chave}` : undefined}
          autoComplete="off"
          required
          value={aberto ? consulta : rotuloSelecionado}
          placeholder={aeroportos ? 'Cidade, aeroporto ou IATA' : 'Cidade ou estado'}
          onFocus={abrirBusca}
          onClick={() => { if (!aberto) abrirBusca(); }}
          onChange={(e) => { setAberto(true); setConsulta(e.target.value); setIndice(0); }}
          onKeyDown={(e) => {
            if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
              e.preventDefault();
              setAberto(true);
              setIndice((atual) => Math.max(0, Math.min(opcoes.length - 1, atual + (e.key === 'ArrowDown' ? 1 : -1))));
            } else if (e.key === 'Enter' && aberto) {
              e.preventDefault();
              if (opcoes[indice]) escolher(opcoes[indice]);
            } else if (e.key === 'Escape' && aberto) {
              e.stopPropagation();
              setAberto(false);
            }
          }}
          className="w-full rounded-xl border border-slate-300 bg-white py-2 pl-8 pr-2 text-sm outline-none focus:border-indigo-500"
        />
        {aberto && (
          <div className="absolute z-10 mt-1 w-full overflow-hidden rounded-xl border border-slate-200 bg-white shadow-lg">
            <ul id={`${id}-opcoes`} role="listbox" aria-label={label} className="max-h-52 overflow-y-auto">
              {opcoes.map((opcao, index) => (
                <li id={`${id}-${opcao.chave}`} key={opcao.chave} role="option" aria-selected={index === indice}
                  onMouseDown={(e) => e.preventDefault()} onClick={() => escolher(opcao)}
                  className={`flex cursor-pointer items-start gap-2 px-3 py-2 text-xs ${index === indice ? 'bg-indigo-50' : 'hover:bg-slate-50'}`}>
                  {opcao.aeroporto ? <Plane aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-indigo-700" />
                    : <MapPin aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-slate-500" />}
                  <div>
                    <span className="block font-semibold text-slate-900">{opcao.titulo}</span>
                    <span className="block text-slate-600">{opcao.detalhe}</span>
                  </div>
                </li>
              ))}
            </ul>
            {!opcoes.length && <p role="status" className="p-3 text-xs text-slate-600">Nenhum resultado no catálogo.</p>}
          </div>
        )}
      </div>
      {onCidadeCriada && (
        <button type="button" aria-expanded={cadastrando} onClick={() => {
          if (!cadastrando && !nome && consulta !== rotuloSelecionado) setNome(consulta.trim());
          setCadastrando(!cadastrando);
        }}
          className="mt-1 text-xs font-medium text-indigo-700 underline">
          {cadastrando ? 'Fechar cadastro' : 'Cadastrar cidade'}
        </button>
      )}
      {cadastrando && (
        <div className="mt-2 space-y-2 rounded-lg border border-slate-200 p-2 text-xs" onKeyDown={(e) => {
          if (e.key === 'Enter') {
            e.preventDefault();
            criarCidade();
          }
        }}>
          <label className="block">Nome da cidade
            <input type="text" value={nome} maxLength={120} onChange={(e) => setNome(e.target.value)}
              className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5" />
          </label>
          <div className="grid grid-cols-2 gap-2">
            <label>Estado / UF
              <input type="text" value={estado} maxLength={50} onChange={(e) => setEstado(e.target.value)}
                className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5" />
            </label>
            <label>País
              <input type="text" value={pais} maxLength={60} onChange={(e) => setPais(e.target.value)}
                className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5" />
            </label>
          </div>
          <button type="button" disabled={salvando || !nome.trim() || !estado.trim() || !pais.trim()} onClick={criarCidade}
            className="rounded-md bg-indigo-600 px-2.5 py-1.5 font-semibold text-white disabled:opacity-50">
            {salvando ? 'Cadastrando…' : 'Cadastrar e selecionar'}
          </button>
          {erro && <p role="alert" className="text-rose-700">{erro}</p>}
        </div>
      )}
    </div>
  );
}
