import React from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import { Car, Compass, LogOut, Map as MapIcon, MapPin, Settings, User } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const navClass = ({ isActive }: { isActive: boolean }) =>
    `flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition ${
      isActive
        ? 'bg-indigo-50 text-indigo-700'
        : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
    }`;

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-[1600px] items-center justify-between gap-4 px-4 py-2.5 sm:px-6">
          <div className="flex items-center gap-6">
            <Link to="/viagens" className="flex items-center gap-2 text-base font-bold text-slate-900">
              <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm">
                <Compass className="h-4 w-4" />
              </span>
              <span className="hidden sm:inline">Simulador de Roteiros</span>
            </Link>

            <nav className="flex items-center gap-1">
              <NavLink to="/viagens" className={navClass}>
                <MapIcon className="h-4 w-4" />
                <span>Minhas Viagens</span>
              </NavLink>
              <NavLink to="/veiculos" className={navClass}>
                <Car className="h-4 w-4" />
                <span>Veículos</span>
              </NavLink>
              <NavLink to="/lugares-app" className={navClass}>
                <MapPin className="h-4 w-4" />
                <span>Cidades &amp; Aeroportos</span>
              </NavLink>
            </nav>
          </div>

          <div className="flex items-center gap-2.5">
            {user?.is_staff && (
              <a
                href="/admin/"
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-600 transition hover:bg-slate-100 hover:text-slate-900"
              >
                <Settings className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Admin</span>
              </a>
            )}
            <div className="flex items-center gap-1.5 rounded-lg bg-slate-100 px-2.5 py-1.5 text-xs font-medium text-slate-700">
              <User className="h-3.5 w-3.5 text-slate-500" />
              <span>{user?.username}</span>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              className="flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-medium text-slate-600 transition hover:bg-rose-50 hover:text-rose-600"
              title="Sair"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Sair</span>
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-[1600px] px-4 py-5 sm:px-6">
        <Outlet />
      </main>
    </div>
  );
}
