import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { Layout } from './components/Layout';
import { LoginPage } from './pages/LoginPage';
import { ViagensPage } from './pages/ViagensPage';
import { SimuladorPage } from './pages/SimuladorPage';
import { VeiculosPage } from './pages/VeiculosPage';
import { LugaresPage } from './pages/LugaresPage';

function PrivateRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-500">
        Carregando sessão...
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route
            element={
              <PrivateRoute>
                <Layout />
              </PrivateRoute>
            }
          >
            <Route path="/" element={<Navigate to="/viagens" replace />} />
            <Route path="/viagens" element={<ViagensPage />} />
            <Route path="/viagens/:viagemId" element={<SimuladorPage />} />
            <Route path="/veiculos" element={<VeiculosPage />} />
            <Route path="/lugares-app" element={<LugaresPage />} />
          </Route>
          <Route path="*" element={<Navigate to="/viagens" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
export default App;
