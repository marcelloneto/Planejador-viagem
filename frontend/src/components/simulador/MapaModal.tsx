import React from 'react';
import { ExternalLink, MapPin } from 'lucide-react';
import { Modal } from '../Modal';

interface Props {
  open: boolean;
  onClose: () => void;
  nome: string;
  endereco?: string;
  url: string | null;
  urlExterno?: string;
}

export function MapaModal({ open, onClose, nome, endereco, url, urlExterno }: Props) {
  return (
    <Modal
      open={open}
      onClose={onClose}
      title={
        <>
          <MapPin className="h-4 w-4 text-indigo-600" />
          {nome || 'Localização'}
        </>
      }
      maxWidthClass="max-w-3xl"
    >
      <div className="space-y-3">
        {(endereco || urlExterno) && (
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
            <span className="min-w-0 truncate">{endereco || ''}</span>
            {urlExterno && (
              <a
                href={urlExterno}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
              >
                <ExternalLink className="h-3.5 w-3.5" />
                Abrir no Google Maps
              </a>
            )}
          </div>
        )}

        {url ? (
          <iframe
            src={url}
            title={nome}
            className="h-[440px] w-full rounded-xl border border-slate-200"
            loading="lazy"
            referrerPolicy="no-referrer-when-downgrade"
            allowFullScreen
          />
        ) : (
          <div className="p-6 text-center text-sm text-rose-600">
            URL de mapa inválida ou não permitida.
          </div>
        )}
      </div>
    </Modal>
  );
}
