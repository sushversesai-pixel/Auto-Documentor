import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import Layout from './components/Layout';
import Landing from './pages/Landing';
import Dashboard from './pages/Dashboard';
import ImportPage from './pages/ImportPage';
import ProjectOverview from './pages/ProjectOverview';
import DocsWorkspace from './pages/DocsWorkspace';
import Architecture from './pages/Architecture';
import Health from './pages/Health';
import SettingsHelp from './pages/SettingsHelp';

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route element={<Layout />}>
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/import" element={<ImportPage />} />
          <Route path="/projects/:id" element={<ProjectOverview />} />
          <Route path="/projects/:id/docs" element={<DocsWorkspace />} />
          <Route path="/projects/:id/architecture" element={<Architecture />} />
          <Route path="/projects/:id/health" element={<Health />} />
          <Route path="/settings" element={<SettingsHelp />} />
        </Route>
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
