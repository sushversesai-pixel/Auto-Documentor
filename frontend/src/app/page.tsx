'use client';

import Link from 'next/link';
import { useTheme } from '@/context/ThemeContext';
import { Sun, Moon, ChevronRight } from 'lucide-react';

export default function Home() {
  const { toggleTheme, theme } = useTheme();

  return (
    <main className="container">
      <nav className="flex justify-between items-center py-12 mb-16" style={{ borderBottom: '1px solid var(--border)' }}>
        <div style={{ fontWeight: 800, fontSize: '1.25rem', textTransform: 'lowercase', letterSpacing: '-0.03em' }}>
          Auto<span style={{ color: 'var(--muted)' }}>Documenter</span>
        </div>
        <div className="flex gap-4">
          <button onClick={toggleTheme} className="btn btn-outline" style={{ borderRadius: '50%', width: '45px', height: '45px', padding: 0 }}>
            {theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}
          </button>
          <Link href="/dashboard" className="btn btn-primary">
            Dashboard
          </Link>
        </div>
      </nav>

      <section className="section" style={{ borderBottom: 'none' }}>
        <div style={{ maxWidth: '800px' }}>
          <h1 style={{ fontSize: '5rem', fontWeight: 800, lineHeight: 1, letterSpacing: '-0.05em', marginBottom: 'var(--space-8)' }}>
            Documentation <br/> <span style={{ color: 'var(--muted)' }}>as a Service.</span>
          </h1>
          <p style={{ fontSize: '1.5rem', color: 'var(--muted)', marginBottom: 'var(--space-12)', fontWeight: 400, lineHeight: 1.5 }}>
            An intelligent engine designed to transform codebases into high-fidelity technical journals automatically.
          </p>
          <Link href="/dashboard" className="btn btn-primary" style={{ padding: '1.25rem 4rem', fontSize: '1.1rem' }}>
            Start Building <ChevronRight size={20} />
          </Link>
        </div>
      </section>

      <section className="grid-cols-3 py-20" style={{ borderTop: '1px solid var(--border)' }}>
        <div className="stat-item">
          <div style={{ height: '2px', background: 'var(--fg)', width: '30px', marginBottom: 'var(--space-6)' }}></div>
          <h3 className="mb-4" style={{ fontSize: '1.25rem', fontWeight: 700 }}>Engine Scan</h3>
          <p style={{ color: 'var(--muted)', fontSize: '0.95rem' }}>
            Recursive analysis of multi-language repositories including Python, Go, and Rust.
          </p>
        </div>
        <div className="stat-item">
          <div style={{ height: '2px', background: 'var(--fg)', width: '30px', marginBottom: 'var(--space-6)' }}></div>
          <h3 className="mb-4" style={{ fontSize: '1.25rem', fontWeight: 700 }}>AST Extraction</h3>
          <p style={{ color: 'var(--muted)', fontSize: '0.95rem' }}>
            Deep metadata harvesting via Abstract Syntax Trees for 100% accuracy in symbols.
          </p>
        </div>
        <div className="stat-item">
          <div style={{ height: '2px', background: 'var(--fg)', width: '30px', marginBottom: 'var(--space-6)' }}></div>
          <h3 className="mb-4" style={{ fontSize: '1.25rem', fontWeight: 700 }}>Static Build</h3>
          <p style={{ color: 'var(--muted)', fontSize: '0.95rem' }}>
            Instant generation of Material MkDocs sites ready for CI/CD deployment.
          </p>
        </div>
      </section>

      <footer className="py-12 flex justify-between items-center" style={{ borderTop: '1px solid var(--border)', fontSize: '0.8rem', color: 'var(--muted)', fontWeight: 500, textTransform: 'uppercase', letterSpacing: '0.05em' }}>
        <div>© 2026 Auto Documenter</div>
        <div className="flex gap-8">
          <span>GitHub</span>
          <span>Terms</span>
          <span>Privacy</span>
        </div>
      </footer>
    </main>
  );
}
