const DOMINIOS_MAPA_PERMITIDOS = [
  'google.com',
  'google.com.br',
  'openstreetmap.org',
  'bing.com',
];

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
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function normalizeDecimalInput(val: string): string {
  const trimmed = val.trim();
  if (!trimmed) return '';
  if (trimmed.includes(',') && !trimmed.includes('.')) {
    return trimmed.replace(',', '.');
  }
  return trimmed;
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
