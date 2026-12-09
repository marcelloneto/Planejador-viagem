export interface UserInfo {
  id: number;
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  is_staff: boolean;
}

export interface Aeroporto {
  id: number;
  cidade: number;
  cidade_nome: string;
  cidade_estado: string;
  nome: string;
  codigo_iata: string;
}

export interface Cidade {
  id: number;
  nome: string;
  estado: string;
  pais: string;
  latitude: string | null;
  longitude: string | null;
  aeroportos: Aeroporto[];
}

export type TipoCombustivelVeiculo =
  | 'GASOLINA'
  | 'ETANOL'
  | 'DIESEL'
  | 'FLEX'
  | 'HIBRIDO'
  | 'ELETRICO';

export interface Veiculo {
  id: number;
  apelido: string;
  modelo: string;
  eh_proprio: boolean;
  tipo_combustivel: TipoCombustivelVeiculo;
  tipo_combustivel_display: string;
  consumo_rodoviario_km_l: string;
  consumo_urbano_km_l: string | null;
  consumo_alcool_rodoviario_km_l: string | null;
  consumo_alcool_urbano_km_l: string | null;
  capacidade_tanque_litros: string | null;
  ativo: boolean;
  criado_em: string;
}

export type MeioTransporte = 'AVIAO' | 'CARRO_PROPRIO' | 'CARRO_ALUGADO' | 'ONIBUS';
export type TipoCombustivelTrecho = 'GASOLINA' | 'ALCOOL';
export type RegimeAlimentacao =
  | 'NENHUM'
  | 'CAFE_MANHA'
  | 'MEIA_PENSAO'
  | 'PENSAO_COMPLETA'
  | 'ALL_INCLUSIVE';
export type CategoriaLink =
  | 'PROMOCAO_VOO'
  | 'HOSPEDAGEM'
  | 'PASSEIO_ATRATIVO'
  | 'GASTRONOMIA'
  | 'ALUGUEL_CARRO'
  | 'ROTEIRO_DICA';

export interface ViagemResumoLista {
  cidade_origem: number | null;
  cidade_origem_nome: string | null;
  origem_place_id: string;
  id: number;
  titulo: string;
  descricao: string;
  criador: number;
  criador_username: string;
  qtd_viajantes: number;
  preco_combustivel_padrao: string;
  preco_alcool_padrao: string;
  criado_em: string;
  atualizado_em: string;
  total_deslocamentos: number;
  total_hospedagens: number;
  total_passeios: number;
  total_links: number;
}

export interface Deslocamento {
  origem_place_id: string;
  destino_place_id: string;
  id: number;
  viagem: number;
  origem_cidade: number;
  origem_cidade_nome: string;
  origem_cidade_estado: string;
  destino_cidade: number;
  destino_cidade_nome: string;
  destino_cidade_estado: string;
  origem_aeroporto: number | null;
  origem_aeroporto_iata: string | null;
  destino_aeroporto: number | null;
  destino_aeroporto_iata: string | null;
  meio_transporte: MeioTransporte;
  meio_transporte_display: string;
  companhia_ou_descricao: string;
  link_oferta: string;
  data_hora_saida: string;
  data_hora_chegada: string;
  valor_passagem_unitaria: string;
  taxas_extras: string;
  veiculo: number | null;
  veiculo_apelido: string | null;
  tipo_combustivel: TipoCombustivelTrecho;
  distancia_km: string;
  consumo_manual_km_l: string | null;
  preco_combustivel_litro: string | null;
  preco_alcool_litro: string | null;
  valor_pedagios: string;
  valor_diaria_aluguel: string;
  dias_aluguel: number;
  selecionado: boolean;
  duracao_horas: number;
  preco_gasolina_efetivo: number;
  preco_alcool_efetivo: number;
  consumo_gasolina_efetivo: number;
  consumo_alcool_efetivo: number;
  custo_gasolina_comparativo: number;
  custo_alcool_comparativo: number;
  custo_combustivel_calculado: number;
  custo_total: number;
}

export interface Hospedagem {
  google_place_id: string;
  id: number;
  viagem: number;
  cidade: number;
  cidade_nome: string;
  cidade_estado: string;
  nome: string;
  endereco: string;
  link_reserva: string;
  link_mapa_embed: string;
  url_mapa_embed_efetiva: string;
  url_google_maps_externo: string;
  valor_diaria: string;
  quantidade_diarias: number;
  taxa_limpeza_ou_servico: string;
  data_checkin: string | null;
  data_checkout_calculada: string | null;
  horario_checkin: string;
  horario_checkout: string;
  regime_alimentacao: RegimeAlimentacao;
  regime_alimentacao_display: string;
  distancia_praia_m: number | null;
  distancia_centro_m: number | null;
  avaliacao_publica: string;
  observacoes: string;
  selecionado: boolean;
  custo_total: number;
  score_atual: number;
}

export interface Passeio {
  id: number;
  viagem: number;
  cidade: number;
  cidade_nome: string;
  cidade_estado: string;
  nome: string;
  descricao: string;
  link_referencia: string;
  link_mapa_embed: string;
  data_hora_inicio: string;
  data_hora_fim: string;
  duracao_horas: string;
  custo_unitario: string;
  custo_deslocamento_local: string;
  selecionado: boolean;
  custo_total: number;
}

export interface LinkSalvo {
  id: number;
  viagem: number;
  cidade: number | null;
  cidade_nome: string | null;
  titulo: string;
  url: string;
  categoria: CategoriaLink;
  categoria_display: string;
  valor_referencia: string | null;
  observacoes: string;
  criado_em: string;
}

export interface EstadiaDestino {
  noites_cobertas: number;
  cidade_id: number;
  cidade_nome: string;
  chegada: string;
  saida: string;
  horas_uteis: number;
  dias_equivalentes: number;
  noites_reais: number;
  diarias_selecionadas: number;
  alertas: string[];
}

export interface SlotHora {
  hora: string;
  status: 'TRANSITO' | 'PASSEIO' | 'HOSPEDAGEM' | 'DISPONIVEL_DESTINO' | 'FORA_VIAGEM' | 'LIVRE';
  titulo: string;
  detalhe: string;
}

export interface CronogramaDia {
  data: string;
  dia_semana: string;
  horas: SlotHora[];
}

export interface Simulacao {
  avisos_planejamento: string[];
  resumo: {
    custo_deslocamentos: number;
    custo_hospedagens: number;
    custo_passeios: number;
    custo_total_geral: number;
    custo_por_pessoa: number;
    qtd_viajantes: number;
    tempo_total_transito_h: number;
    tempo_total_util_h: number;
    km_total_geral: number;
    km_carro: number;
  };
  estadias_destinos: EstadiaDestino[];
  scores_hospedagens: Record<string, number>;
  cronograma_dias: CronogramaDia[];
  distancias: {
    km_total_geral: number;
    km_carro: number;
    km_outros_meios: number;
    media_km_por_dia_rodado: number;
    por_periodo: {
      ida: number;
      deslocamentos_internos: number;
      volta: number;
    };
    por_trecho: Array<{
      ordem: number;
      trajeto: string;
      meio: string;
      data: string;
      km: number;
      velocidade_media_kmh: number;
    }>;
    por_dia: Array<{ data: string; km: number }>;
  };
}

export interface ViagemCompletaResponse {
  ok?: boolean;
  viagem: ViagemResumoLista;
  deslocamentos: Deslocamento[];
  hospedagens: Hospedagem[];
  passeios: Passeio[];
  links_salvos: LinkSalvo[];
  simulacao: Simulacao;
  contadores?: {
    deslocamento: number;
    hospedagem: number;
    passeio: number;
    link: number;
  };
}

export type ClimaIconeKey =
  | 'sol'
  | 'lua'
  | 'parcial_dia'
  | 'parcial_noite'
  | 'nublado'
  | 'neblina'
  | 'garoa'
  | 'chuva'
  | 'neve'
  | 'tempestade';

export interface ClimaAtual {
  temp: number;
  weather_code: number | null;
  is_day: boolean;
  icone: ClimaIconeKey;
  descricao: string;
}

export interface ClimaDia {
  data: string;
  tipo: 'previsao' | 'historico';
  temp_min: number | null;
  temp_max: number | null;
  weather_code: number | null;
  icone: ClimaIconeKey;
  descricao: string;
  prob_chuva_max: number | null;
  precipitacao_mm?: number | null;
  precipitacao_media_mm?: number | null;
  uv_max: number | null;
  sunrise: string | null;
  sunset: string | null;
}

export interface ClimaHora {
  temp: number | null;
  sensacao: number | null;
  weather_code: number | null;
  is_day: boolean;
  icone: ClimaIconeKey;
  descricao: string;
  prob_chuva: number | null;
  precipitacao_mm: number;
  vento_kmh: number | null;
  nuvens_pct: number | null;
  uv_index: number | null;
}

export interface ClimaEstadia {
  cidade_id: number;
  cidade_nome: string;
  tipo: 'previsao' | 'historico';
  atual: ClimaAtual | null;
  resumo_periodo: {
    temp_min: number | null;
    temp_max: number | null;
    prob_chuva_max: number | null;
    precipitacao_total_mm?: number | null;
    precipitacao_media_mm: number | null;
    pct_dias_chuva: number | null;
    uv_max: number | null;
    icone: ClimaIconeKey;
    descricao: string;
  };
  alertas_clima: string[];
}

export interface ClimaGradeDia {
  cidade_nome: string;
  tipo: 'previsao' | 'historico';
  dia: ClimaDia;
  horas: Record<string, ClimaHora>;
}

export interface ClimaViagemResponse {
  ok: boolean;
  estadias_clima: Array<ClimaEstadia | null>;
  grade_clima: Record<string, ClimaGradeDia>;
}
