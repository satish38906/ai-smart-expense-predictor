import { Navigate, Route, Routes } from 'react-router-dom';
import { useAuth } from './auth';
import AuthPage from './AuthPage';
import Layout from './components/Layout';
import { Spinner } from './components/ui';
import Analytics from './pages/Analytics';
import Budgets from './pages/Budgets';
import Categories from './pages/Categories';
import Dashboard from './pages/Dashboard';
import Expenses from './pages/Expenses';
import Income from './pages/Income';
import Predictions from './pages/Predictions';
import Profile from './pages/Profile';
import Suggestions from './pages/Suggestions';

function Protected({ children }) {
  const { user, booting } = useAuth();
  if (booting) return <Spinner label="Restoring your session…" />;
  return user ? children : <Navigate to="/login" replace />;
}

function GuestOnly({ children }) {
  const { user, booting } = useAuth();
  if (booting) return <Spinner label="Restoring your session…" />;
  return user ? <Navigate to="/dashboard" replace /> : children;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<GuestOnly><AuthPage /></GuestOnly>} />
      <Route path="/register" element={<GuestOnly><AuthPage /></GuestOnly>} />
      <Route element={<Protected><Layout /></Protected>}>
        <Route index element={<Navigate to="/dashboard" replace />} />
        <Route path="dashboard" element={<Dashboard />} />
        <Route path="expenses" element={<Expenses />} />
        <Route path="income" element={<Income />} />
        <Route path="categories" element={<Categories />} />
        <Route path="budgets" element={<Budgets />} />
        <Route path="predictions" element={<Predictions />} />
        <Route path="suggestions" element={<Suggestions />} />
        <Route path="analytics" element={<Analytics />} />
        <Route path="profile" element={<Profile />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
