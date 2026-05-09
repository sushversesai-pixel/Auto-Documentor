import Link from 'next/link';
import ThemeToggle from '@/components/ThemeToggle';

export default function Home() {
  return (
    <main className="min-h-screen flex flex-col">
      <header className="flex items-center justify-between p-6 border-b border-[var(--border)]">
        <div className="font-bold text-xl tracking-tight">Auto-Documenter</div>
        <div className="flex items-center gap-4">
          <ThemeToggle />
          <Link href="/dashboard" className="minimal-button text-sm">
            Dashboard
          </Link>
        </div>
      </header>

      <div className="flex-1 flex flex-col items-center justify-center text-center px-6 max-w-4xl mx-auto">
        <h1 className="text-4xl sm:text-6xl font-bold tracking-tight mb-6">
          Code documentation, <br className="hidden sm:block" /> automated.
        </h1>
        
        <p className="text-lg text-neutral-500 dark:text-neutral-400 mb-10 max-w-2xl leading-relaxed">
          A minimalist AI-powered system that deeply analyzes your codebase and generates comprehensive, accurate documentation instantly.
        </p>
        
        <div className="flex gap-4">
          <Link href="/dashboard" className="minimal-button text-lg">
            Get Started
          </Link>
        </div>
      </div>

      <div className="w-full border-t border-[var(--border)] py-20 px-6">
        <div className="max-w-5xl mx-auto grid grid-cols-1 md:grid-cols-3 gap-8">
          {[
            {
              title: "Multi-Language",
              desc: "Supports Python, JavaScript, and TypeScript natively."
            },
            {
              title: "Intelligent Parsing",
              desc: "Understands context and intent via AST code analysis."
            },
            {
              title: "Bring Your Own Key",
              desc: "Use the default free models, or plug in your own API key."
            }
          ].map((feature, i) => (
            <div key={i} className="minimal-card p-8">
              <h3 className="text-lg font-semibold mb-3">{feature.title}</h3>
              <p className="text-neutral-500 dark:text-neutral-400 text-sm leading-relaxed">{feature.desc}</p>
            </div>
          ))}
        </div>
      </div>
    </main>
  );
}
