import React from 'react';
import {
  Cloud,
  CloudDrizzle,
  CloudFog,
  CloudLightning,
  CloudMoon,
  CloudRain,
  CloudSnow,
  CloudSun,
  Moon,
  Sun,
} from 'lucide-react';
import type { ClimaIconeKey } from '../../types';

export function ClimaIcone({
  icone,
  className = 'h-4 w-4',
}: {
  icone: ClimaIconeKey | string;
  className?: string;
}) {
  switch (icone) {
    case 'sol':
      return <Sun className={`${className} text-amber-500`} />;
    case 'lua':
      return <Moon className={`${className} text-indigo-400`} />;
    case 'parcial_dia':
      return <CloudSun className={`${className} text-amber-500`} />;
    case 'parcial_noite':
      return <CloudMoon className={`${className} text-indigo-400`} />;
    case 'neblina':
      return <CloudFog className={`${className} text-slate-400`} />;
    case 'garoa':
      return <CloudDrizzle className={`${className} text-sky-500`} />;
    case 'chuva':
      return <CloudRain className={`${className} text-sky-600`} />;
    case 'neve':
      return <CloudSnow className={`${className} text-cyan-500`} />;
    case 'tempestade':
      return <CloudLightning className={`${className} text-violet-600`} />;
    default:
      return <Cloud className={`${className} text-slate-400`} />;
  }
}
