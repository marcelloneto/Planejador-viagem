import React, { useState } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import { Compass, KeyRound, Lock, Mail, User, UserPlus } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

type AuthMode = 'login' | 'register';

export function LoginPage() {
  const { user, login, register, registrationEnabled, inviteCodeRequired } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState<AuthMode>('login');
  const [firstName, setFirstName] = useState('');
  const [username, setUsername] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [passwordConfirm, setPasswordConfirm] = useState('');
  const [inviteCode, setInviteCode] = useState('');
  const [erro, setErro] = useState('');
  const [submitting, setSubmitting] = useState(false);

  if (user) {
    return <Navigate to="/viagens" replace />;
  }

  const effectiveMode: AuthMode = registrationEnabled ? mode : 'login';
  const senhasDivergentes =
    effectiveMode === 'register' &&
    passwordConfirm.length > 0 &&
    password !== passwordConfirm;

  const trocarModo = (novoModo: AuthMode) => {
    setMode(novoModo);
    setErro('');
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErro('');

    if (effectiveMode === 'register') {
      if (password !== passwordConfirm) {
        setErro('As senhas informadas não conferem.');
        return;
      }
      setSubmitting(true);
      try {
        await register({
          username: username.trim(),
          first_name: firstName.trim(),
          email: email.trim(),
          password,
          password_confirm: passwordConfirm,
          invite_code: inviteCodeRequired ? inviteCode.trim() : undefined,
        });
        navigate('/viagens', { replace: true });
      } catch (err) {
        setErro(err instanceof Error ? err.message : 'Não foi possível concluir o cadastro.');
      } finally {
        setSubmitting(false);
      }
      return;
    }

    setSubmitting(true);
    try {
      await login(username.trim(), password);
      navigate('/viagens', { replace: true });
    } catch (err) {
      setErro(err instanceof Error ? err.message : 'Falha ao autenticar.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-slate-100 via-indigo-50/40 to-slate-100 p-4">
      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 shadow-xl">
        <div className="mb-6 flex flex-col items-center text-center">
          <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-600 text-white shadow-md">
            <Compass className="h-6 w-6" />
          </div>
          <h1 className="text-xl font-bold text-slate-900">Simulador de Roteiros</h1>
          <p className="mt-1 text-sm text-slate-500">
            Planeje, compare custos e simule seus roteiros de viagem
          </p>
        </div>

        {registrationEnabled && (
          <div className="mb-5 grid grid-cols-2 rounded-xl bg-slate-100 p-1">
            <button
              type="button"
              onClick={() => trocarModo('login')}
              className={`rounded-lg py-2 text-xs font-semibold transition ${
                effectiveMode === 'login'
                  ? 'bg-white text-indigo-700 shadow-sm'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              Entrar
            </button>
            <button
              type="button"
              onClick={() => trocarModo('register')}
              className={`flex items-center justify-center gap-1.5 rounded-lg py-2 text-xs font-semibold transition ${
                effectiveMode === 'register'
                  ? 'bg-white text-indigo-700 shadow-sm'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <UserPlus className="h-3.5 w-3.5" />
              Criar conta
            </button>
          </div>
        )}

        {erro && (
          <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700">
            {erro}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          {effectiveMode === 'register' && (
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Nome <span className="font-normal text-slate-400">(opcional)</span>
              </label>
              <div className="relative">
                <User className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  type="text"
                  value={firstName}
                  onChange={(e) => setFirstName(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 py-2.5 pr-3 pl-9 text-sm outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                  placeholder="Como você prefere ser chamado"
                />
              </div>
            </div>
          )}

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Usuário</label>
            <div className="relative">
              <User className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                required
                autoFocus
                autoComplete="username"
                className="w-full rounded-xl border border-slate-300 py-2.5 pr-3 pl-9 text-sm outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                placeholder={
                  effectiveMode === 'register'
                    ? 'Escolha um usuário (mín. 3 caracteres, sem espaços)'
                    : 'Seu nome de usuário'
                }
              />
            </div>
          </div>

          {effectiveMode === 'register' && (
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                E-mail <span className="font-normal text-slate-400">(opcional)</span>
              </label>
              <div className="relative">
                <Mail className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  autoComplete="email"
                  className="w-full rounded-xl border border-slate-300 py-2.5 pr-3 pl-9 text-sm outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                  placeholder="seu@email.com"
                />
              </div>
            </div>
          )}

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Senha</label>
            <div className="relative">
              <Lock className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                autoComplete={effectiveMode === 'register' ? 'new-password' : 'current-password'}
                className="w-full rounded-xl border border-slate-300 py-2.5 pr-3 pl-9 text-sm outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                placeholder={
                  effectiveMode === 'register' ? 'Mínimo 8 caracteres' : 'Sua senha'
                }
              />
            </div>
          </div>

          {effectiveMode === 'register' && (
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Confirmar senha
              </label>
              <div className="relative">
                <Lock className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  type="password"
                  value={passwordConfirm}
                  onChange={(e) => setPasswordConfirm(e.target.value)}
                  required
                  autoComplete="new-password"
                  className={`w-full rounded-xl border py-2.5 pr-3 pl-9 text-sm outline-none transition focus:ring-2 ${
                    senhasDivergentes
                      ? 'border-rose-400 focus:border-rose-500 focus:ring-rose-100'
                      : 'border-slate-300 focus:border-indigo-500 focus:ring-indigo-100'
                  }`}
                  placeholder="Repita sua senha"
                />
              </div>
              {senhasDivergentes && (
                <p className="mt-1 text-xs text-rose-600">As senhas não conferem.</p>
              )}
            </div>
          )}

          {effectiveMode === 'register' && inviteCodeRequired && (
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Código de convite
              </label>
              <div className="relative">
                <KeyRound className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  type="text"
                  value={inviteCode}
                  onChange={(e) => setInviteCode(e.target.value)}
                  required
                  className="w-full rounded-xl border border-slate-300 py-2.5 pr-3 pl-9 text-sm outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                  placeholder="Informe o código de convite"
                />
              </div>
            </div>
          )}

          <button
            type="submit"
            disabled={submitting || senhasDivergentes}
            className="w-full rounded-xl bg-indigo-600 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 disabled:opacity-60"
          >
            {submitting
              ? effectiveMode === 'register'
                ? 'Criando conta...'
                : 'Entrando...'
              : effectiveMode === 'register'
                ? 'Criar conta e entrar'
                : 'Entrar'}
          </button>
        </form>
      </div>
    </div>
  );
}
