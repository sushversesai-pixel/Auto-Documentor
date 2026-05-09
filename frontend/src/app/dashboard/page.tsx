'use client';

import { useState, useEffect } from 'react';
import Link from 'next/link';
import { 
  LayoutDashboard, 
  FolderRoot, 
  Settings, 
  Upload, 
  CheckCircle2, 
  XCircle, 
  ExternalLink,
  AlertCircle,
  Trash2,
} from 'lucide-react';
import { GithubIcon as Github } from '@/components/GithubIcon';
import { API_BASE_URL } from '@/lib/apiBase';

interface HistoryItem {
  id: number;
  project_name: string;
  site_slug: string;
  status: string;
  coverage: number;
  created_at: string;
}

interface Stats {
  total_repos: number;
  avg_coverage: number;
  total_tasks: number;
}

export default function Dashboard() {
  const [isGenerating, setIsGenerating] = useState(false);
  const [repoUrl, setRepoUrl] = useState('');
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [stats, setStats] = useState<Stats>({ total_repos: 0, avg_coverage: 0, total_tasks: 0 });
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [showGuide, setShowGuide] = useState(false);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  useEffect(() => {
    fetchData();
    // Check for token or error in URL
    const urlParams = new URLSearchParams(window.location.search);
    const token = urlParams.get('token');
    const error = urlParams.get('error');
    
    if (token) {
      localStorage.setItem('gh_token', token);
      window.history.replaceState({}, document.title, "/dashboard");
    }
    
    if (error) {
      setErrorMsg(decodeURIComponent(error));
      window.history.replaceState({}, document.title, "/dashboard");
    }
  }, []);

  const handleConnectGithub = () => {
    window.location.href = `${API_BASE_URL}/api/auth/login`;
  };

  const fetchData = async () => {
    setLoading(true);
    try {
      const [historyRes, statsRes] = await Promise.all([
        fetch(`${API_BASE_URL}/api/history`),
        fetch(`${API_BASE_URL}/api/stats`),
      ]);
      
      if (historyRes.ok) setHistory(await historyRes.json());
      if (statsRes.ok) setStats(await statsRes.json());
    } catch (error) {
      console.error("Failed to fetch dashboard data:", error);
    } finally {
      setLoading(false);
    }
  };

  const handleDeleteTask = async (item: HistoryItem) => {
    const ok = window.confirm(
      `Delete documentation for “${item.project_name}”? This removes the generated site and this activity row. If it is the only build for that project, the stored clone or upload folder is removed as well.`
    );
    if (!ok) return;

    setDeletingId(item.id);
    setErrorMsg(null);
    try {
      const res = await fetch(`${API_BASE_URL}/api/tasks/${item.id}`, {
        method: 'DELETE',
      });
      if (res.ok) {
        await fetchData();
      } else {
        const data = await res.json().catch(() => ({}));
        setErrorMsg(
          typeof data.detail === 'string'
            ? data.detail
            : 'Could not delete documentation.'
        );
      }
    } catch {
      setErrorMsg('Could not delete documentation.');
    } finally {
      setDeletingId(null);
    }
  };

  const handleRepoSubmit = async () => {
    if (!repoUrl) return;
    setIsGenerating(true);
    try {
      const response = await fetch(`${API_BASE_URL}/api/clone`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url: repoUrl }),
      });

      if (response.ok) {
        await fetchData();
        setRepoUrl('');
        alert('Repository cloned and documentation generated!');
      } else {
        const data = await response.json();
        setErrorMsg(data.detail || 'Failed to process repository.');
      }
    } catch {
      setErrorMsg('An error occurred during repository processing.');
    } finally {
      setIsGenerating(false);
    }
  };

  const handleFileUpload = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;

    setIsGenerating(true);
    const formData = new FormData();
    formData.append('file', file);

    try {
      const response = await fetch(`${API_BASE_URL}/api/upload`, {
        method: 'POST',
        body: formData,
      });

      if (response.ok) {
        await fetchData(); // Refresh data
        alert('Documentation generated successfully!');
      } else {
        alert('Failed to generate documentation.');
      }
    } catch (error) {
      console.error("Upload failed:", error);
      alert('An error occurred during upload.');
    } finally {
      setIsGenerating(false);
    }
  };

  return (
    <div className="dashboard-layout">
      {/* Sidebar */}
      <aside style={{ borderRight: '1px solid var(--border)', padding: 'var(--space-12) var(--space-8)', background: 'var(--surface)' }}>
        <div style={{ fontWeight: 800, fontSize: '1.25rem', marginBottom: 'var(--space-20)', letterSpacing: '-0.03em' }}>
          Auto<span style={{ color: 'var(--muted)' }}>Doc</span>
        </div>
        <nav className="flex w-full" style={{ flexDirection: 'column', gap: 'var(--space-2)' }}>
          <Link href="/dashboard" className="flex items-center gap-4 btn btn-primary w-full" style={{ justifyContent: 'flex-start' }}>
            <LayoutDashboard size={20} /> Dashboard
          </Link>
          <Link href="/" className="flex items-center gap-4 btn btn-outline w-full" style={{ justifyContent: 'flex-start', border: 'none', color: 'var(--muted)' }}>
            <FolderRoot size={20} /> Projects
          </Link>
          <button 
            onClick={() => setShowGuide(!showGuide)}
            className="flex items-center gap-4 btn btn-outline w-full" 
            style={{ justifyContent: 'flex-start', border: 'none', color: 'var(--muted)' }}
          >
            <AlertCircle size={20} /> Usage Guide
          </button>
          <Link href="/" className="flex items-center gap-4 btn btn-outline w-full" style={{ justifyContent: 'flex-start', border: 'none', color: 'var(--muted)' }}>
            <Settings size={20} /> Settings
          </Link>
        </nav>
      </aside>

      {/* Main Content */}
      <main style={{ padding: 'var(--space-16) var(--space-20)', maxWidth: '1600px', width: '100%', margin: '0 auto' }}>
        <header className="flex justify-between items-baseline mb-20">
          <div>
            <h1 style={{ fontSize: '3rem', fontWeight: 800, letterSpacing: '-0.04em', marginBottom: 'var(--space-2)' }}>Overview</h1>
            <p style={{ color: 'var(--muted)', fontSize: '1.1rem' }}>Manage and deploy your technical documentation engine.</p>
          </div>
          <button className="btn btn-outline" onClick={handleConnectGithub}>
            <Github size={20} /> Connect GitHub
          </button>
        </header>

        {showGuide && (
          <section className="section" style={{ padding: 'var(--space-12)', background: 'var(--surface)' }}>
            <h3 className="mb-8" style={{ fontSize: '1.5rem', fontWeight: 700 }}>Quick Start Guide</h3>
            <div className="grid-cols-3">
              <div>
                <div style={{ fontWeight: 800, fontSize: '0.75rem', color: 'var(--muted)', marginBottom: 'var(--space-4)', textTransform: 'uppercase' }}>Step 01</div>
                <p style={{ fontWeight: 500 }}>Authorize GitHub to access repositories or use public URLs.</p>
              </div>
              <div>
                <div style={{ fontWeight: 800, fontSize: '0.75rem', color: 'var(--muted)', marginBottom: 'var(--space-4)', textTransform: 'uppercase' }}>Step 02</div>
                <p style={{ fontWeight: 500 }}>Provide a repository link or upload a source code archive.</p>
              </div>
              <div>
                <div style={{ fontWeight: 800, fontSize: '0.75rem', color: 'var(--muted)', marginBottom: 'var(--space-4)', textTransform: 'uppercase' }}>Step 03</div>
                <p style={{ fontWeight: 500 }}>Our AI builds and generates your professional MkDocs site.</p>
              </div>
            </div>
          </section>
        )}

        {errorMsg && (
          <div className="mb-16" style={{ padding: 'var(--space-4) var(--space-8)', border: '1px solid #f87171', color: '#991b1b', background: '#fef2f2', display: 'flex', alignItems: 'center', gap: 'var(--space-4)', fontWeight: 600 }}>
            <AlertCircle size={20} />
            <span>{errorMsg}</span>
            <button onClick={() => setErrorMsg(null)} style={{ marginLeft: 'auto', background: 'none', border: 'none', cursor: 'pointer', fontSize: '1.2rem' }}>✕</button>
          </div>
        )}

        {/* Multi-Input Section */}
        <section className="section">
          <div className="grid-cols-2">
            <div style={{ paddingRight: 'var(--space-12)', borderRight: '1px solid var(--border)' }}>
              <h2 className="mb-4" style={{ fontSize: '1.5rem', fontWeight: 700 }}>Import via URL</h2>
              <p className="mb-8" style={{ color: 'var(--muted)' }}>Clone any public repository directly into the engine.</p>
              <div className="flex gap-2">
                <input 
                  type="text" 
                  className="input-base"
                  placeholder="https://github.com/user/repo" 
                  value={repoUrl}
                  onChange={(e) => setRepoUrl(e.target.value)}
                />
                <button 
                  onClick={handleRepoSubmit}
                  disabled={isGenerating || !repoUrl}
                  className="btn btn-primary"
                >
                  {isGenerating ? 'Cloning...' : 'Analyze'}
                </button>
              </div>
            </div>
            <div>
              <h2 className="mb-4" style={{ fontSize: '1.5rem', fontWeight: 700 }}>Upload Local Source</h2>
              <p className="mb-8" style={{ color: 'var(--muted)' }}>Process a project archive for instant generation.</p>
              <label className="btn btn-primary" style={{ cursor: 'pointer' }}>
                <Upload size={20} /> {isGenerating ? 'Processing...' : 'Upload Archive'}
                <input type="file" hidden onChange={handleFileUpload} disabled={isGenerating} />
              </label>
            </div>
          </div>
        </section>

        {/* Analytics Summary */}
        <section className="section grid-cols-3">
          <div className="stat-item">
            <div className="stat-label mb-2">Active Repositories</div>
            <div className="stat-value">{stats.total_repos}</div>
          </div>
          <div className="stat-item">
            <div className="stat-label mb-2">Average Coverage</div>
            <div className="stat-value">{stats.avg_coverage}%</div>
          </div>
          <div className="stat-item">
            <div className="stat-value" style={{ fontSize: '1rem', fontWeight: 600, color: 'var(--muted)', marginBottom: 'var(--space-2)' }}>System Health</div>
            <div className="flex items-center gap-2" style={{ color: '#059669', fontWeight: 700, fontSize: '1.25rem' }}>
              <CheckCircle2 size={20} /> Operational
            </div>
          </div>
        </section>

        {/* History Table */}
        <section className="section-last">
          <div className="flex justify-between items-end mb-8">
            <h3 style={{ fontSize: '1.5rem', fontWeight: 700 }}>Recent Activity</h3>
            <span style={{ fontSize: '0.9rem', color: 'var(--muted)', fontWeight: 500 }}>System build logs</span>
          </div>
          
          <div style={{ borderTop: '2px solid var(--fg)', paddingTop: 'var(--space-4)' }}>
            {loading ? (
              <div style={{ padding: 'var(--space-20)', textAlign: 'center', color: 'var(--muted)', fontWeight: 600 }}>Syncing...</div>
            ) : history.length === 0 ? (
              <div style={{ padding: 'var(--space-20)', textAlign: 'center', color: 'var(--muted)' }}>No records found.</div>
            ) : (
              <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                <thead>
                  <tr style={{ borderBottom: '1px solid var(--border)' }}>
                    <th style={{ padding: '1.5rem 1rem', textAlign: 'left', fontWeight: 700, fontSize: '0.8rem', color: 'var(--muted)', textTransform: 'uppercase' }}>Project</th>
                    <th style={{ padding: '1.5rem 1rem', textAlign: 'left', fontWeight: 700, fontSize: '0.8rem', color: 'var(--muted)', textTransform: 'uppercase' }}>Status</th>
                    <th style={{ padding: '1.5rem 1rem', textAlign: 'left', fontWeight: 700, fontSize: '0.8rem', color: 'var(--muted)', textTransform: 'uppercase' }}>Coverage</th>
                    <th style={{ padding: '1.5rem 1rem', textAlign: 'right', fontWeight: 700, fontSize: '0.8rem', color: 'var(--muted)', textTransform: 'uppercase' }}>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {history.map(item => (
                    <tr key={item.id} style={{ borderBottom: '1px solid var(--border)' }}>
                      <td style={{ padding: '2rem 1rem' }}>
                        <div style={{ fontWeight: 700, fontSize: '1.1rem' }}>{item.project_name}</div>
                        <div style={{ fontSize: '0.85rem', color: 'var(--muted)' }}>
                          {new Date(item.created_at).toLocaleDateString('en-US', {
                            year: 'numeric',
                            month: 'short',
                            day: 'numeric',
                          })}
                        </div>
                      </td>
                      <td style={{ padding: '1rem' }}>
                        <div className="flex items-center gap-2" style={{ fontWeight: 700, fontSize: '0.9rem', color: item.status === 'COMPLETED' ? 'var(--fg)' : '#991b1b' }}>
                          {item.status === 'COMPLETED' ? <CheckCircle2 size={16} /> : <XCircle size={16} />}
                          {item.status}
                        </div>
                      </td>
                      <td style={{ padding: '1rem', fontWeight: 600, fontSize: '1.1rem' }}>{item.coverage}%</td>
                      <td style={{ padding: '1rem', textAlign: 'right' }}>
                        <div className="flex items-center justify-end gap-2" style={{ flexWrap: 'wrap' }}>
                          <button 
                            type="button"
                            className="btn btn-outline" 
                            style={{ padding: '0.5rem 1rem', fontSize: '0.8rem' }}
                            onClick={() =>
                              window.open(
                                `${API_BASE_URL}/docs/sites/${encodeURIComponent(item.site_slug)}/site/`,
                                '_blank'
                              )
                            }
                          >
                            View <ExternalLink size={14} />
                          </button>
                          <button
                            type="button"
                            className="btn btn-outline"
                            style={{
                              padding: '0.5rem 1rem',
                              fontSize: '0.8rem',
                              color: '#991b1b',
                              borderColor: 'rgba(153, 27, 27, 0.35)',
                            }}
                            disabled={deletingId === item.id}
                            onClick={() => handleDeleteTask(item)}
                            title="Delete generated documentation"
                          >
                            {deletingId === item.id ? '…' : <><Trash2 size={14} /> Delete</>}
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </section>
      </main>
    </div>
  );
}
