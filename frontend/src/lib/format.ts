const DOMINIOS_MAPA_PERMITIDOS = [
  'google.com',
  'google.com.br',
  'openstreetmap.org',
  'bing.com',
];
const FUSO_ROTEIRO = 'America/Sao_Paulo';

export function formatBRL(valor: number | string | null | undefined): string {
  const num = typeof valor === 'string' ? parseFloat(valor) : Number(valor ?? 0);
  if (Number.isNaN(num)) return 'R$ 0,00';
  return num.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
}

export function formatDateTimeBR(iso: string | null | undefined): string {
  if (!iso) return '-';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString('pt-BR', {
    timeZone: FUSO_ROTEIRO,
    day: '2-digit',
    month: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function formatDateBR(dateStr: string | null | undefined): string {
  if (!dateStr) return '-';
  const parts = dateStr.split('-');
  if (parts.length === 3) {
    return `${parts[2]}/${parts[1]}`;
  }
  return dateStr;
}

export function toDateTimeLocal(iso: string | null | undefined): string {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  const formato = new Intl.DateTimeFormat('en-CA', {
    timeZone: FUSO_ROTEIRO, year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
  });
  const partes = Object.fromEntries(formato.formatToParts(d).map(({ type, value }) => [type, value]));
  return `${partes.year}-${partes.month}-${partes.day}T${partes.hour}:${partes.minute}`;
}

export function normalizeDecimalInput(val: string): string {
  const trimmed = val.trim();
  if (!trimmed) return '';
  if (trimmed.includes(',') && !trimmed.includes('.')) {
    return trimmed.replace(',', '.');
  }
  return trimmed;
}

export function normalizarBusca(texto: string): string {
  return texto.normalize('NFD').replace(/\p{Diacritic}/gu, '').toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
}

export function somarMinutosHorarioLocal(valor: string, minutos: number): string {
  if (!valor) return '';
  const instante = Date.parse(`${valor}Z`);
  if (!Number.isFinite(instante)) return '';
  return new Date(instante + Math.round(minutos) * 60_000).toISOString().slice(0, 16);
}

export function urlGooglePlace(placeId: string, cidade: string): string {
  const parametros = new URLSearchParams({ api: '1', query: cidade, query_place_id: placeId });
  return `https://www.google.com/maps/search/?${parametros}`;
}

export function urlRotaGoogle(origem: string, destino: string, origemPlaceId: string, destinoPlaceId: string): string {
  const params = new URLSearchParams({ api: '1', origin: origem, destination: destino, travelmode: 'driving' });
  if (origemPlaceId) params.set('origin_place_id', origemPlaceId);
  if (destinoPlaceId) params.set('destination_place_id', destinoPlaceId);
  return `https://www.google.com/maps/dir/?${params}`;
}

export function extractSafeMapUrl(valor: string | null | undefined): string | null {
  const bruto = String(valor || '').trim();
  if (!bruto) return null;

  const matchIframe = bruto.match(/<iframe[^>]+src=["']([^"']+)["']/i);
  const candidato = matchIframe ? matchIframe[1].trim() : bruto;

  try {
    const parsed = new URL(candidato);
    if (parsed.protocol !== 'https:') return null;
    const host = parsed.hostname.toLowerCase();
    const permitido = DOMINIOS_MAPA_PERMITIDOS.some(
      (dom) => host === dom || host.endsWith(`.${dom}`)
    );
    return permitido ? parsed.toString() : null;
  } catch {
    return null;
  }
}
