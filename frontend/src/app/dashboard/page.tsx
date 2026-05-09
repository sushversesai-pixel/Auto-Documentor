"use client";

import { useState } from 'react';
import Link from 'next/link';
import ThemeToggle from '@/components/ThemeToggle';

export default function Dashboard() {
  const [inputType, setInputType] = useState<'file' | 'github'>('file');
  const [apiKey, setApiKey] = useState('');
  const [model, setModel] = useState('groq');
  const [githubUrl, setGithubUrl] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setResult(null);

    try {
      let response;
      if (inputType === 'file' && file) {
        const formData = new FormData();
        formData.append('file', file);
        formData.append('ai_model', model);
        formData.append('api_key', apiKey);

        response = await fetch('http://localhost:8000/api/upload', {
          method: 'POST',
          body: formData,
        });
      } else if (inputType === 'github' && githubUrl) {
        response = await fetch('http://localhost:8000/api/github', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            repo_url: githubUrl,
            ai_model: model,
            api_key: apiKey
          }),
        });
      }

      if (response && response.ok) {
        const data = await response.json();
        setResult(data.documentation);
      } else {
        const error = response ? await response.json() : { detail: 'Unknown error' };
        alert(`Error: ${error.detail}`);
      }
    } catch (err) {
      alert("Failed to connect to the backend API.");
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col">
      <header className="flex items-center justify-between p-6 border-b border-[var(--border)]">
        <div className="flex items-center gap-4">
          <Link href="/" className="font-bold text-xl tracking-tight hover:opacity-80">Auto-Documenter</Link>
          <span className="text-[var(--border)]">|</span>
          <span className="text-sm font-medium">Workspace</span>
        </div>
        <ThemeToggle />
      </header>

      <main className="flex-1 p-6 max-w-7xl mx-auto w-full grid grid-cols-1 lg:grid-cols-12 gap-8">
        
        {/* Controls Panel */}
        <div className="lg:col-span-4 space-y-6">
          <div className="minimal-card p-6">
            <h2 className="font-semibold mb-4">Configuration</h2>
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium mb-1.5">AI Model</label>
                <select 
                  value={model}
                  onChange={(e) => setModel(e.target.value)}
                  className="minimal-input"
                >
                  <option value="groq">Groq (Llama 3) - Default</option>
                  <option value="gemini">Google Gemini</option>
                  <option value="gpt-5">OpenAI GPT-5</option>
                </select>
              </div>

              <div>
                <label className="block text-sm font-medium mb-1.5 flex justify-between">
                  <span>API Key</span>
                  <span className="text-xs text-neutral-500 font-normal mt-0.5">Optional</span>
                </label>
                <input 
                  type="password"
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  placeholder="Leave empty to use default key"
                  className="minimal-input"
                />
              </div>
            </div>
          </div>

          <div className="minimal-card p-6">
            <div className="flex bg-[var(--surface-hover)] p-1 rounded-lg mb-6">
              <button 
                onClick={() => setInputType('file')}
                className={`flex-1 py-1.5 text-sm font-medium rounded-md transition-all ${inputType === 'file' ? 'bg-[var(--background)] shadow-sm' : 'text-neutral-500'}`}
              >
                File
              </button>
              <button 
                onClick={() => setInputType('github')}
                className={`flex-1 py-1.5 text-sm font-medium rounded-md transition-all ${inputType === 'github' ? 'bg-[var(--background)] shadow-sm' : 'text-neutral-500'}`}
              >
                GitHub
              </button>
            </div>

            <form onSubmit={handleSubmit} className="space-y-6">
              {inputType === 'file' ? (
                <div>
                  <label className="block text-sm font-medium mb-1.5">Source File</label>
                  <div className="border-2 border-dashed border-[var(--border)] rounded-lg p-6 text-center hover:bg-[var(--surface-hover)] transition-colors cursor-pointer">
                    <input 
                      type="file" 
                      onChange={(e) => setFile(e.target.files?.[0] || null)}
                      className="hidden" 
                      id="file-upload" 
                      required={inputType === 'file'}
                    />
                    <label htmlFor="file-upload" className="cursor-pointer text-sm font-medium text-neutral-500">
                      {file ? <span className="text-[var(--foreground)]">{file.name}</span> : <span>Click to upload file</span>}
                    </label>
                  </div>
                </div>
              ) : (
                <div>
                  <label className="block text-sm font-medium mb-1.5">Repository URL</label>
                  <input 
                    type="url"
                    value={githubUrl}
                    onChange={(e) => setGithubUrl(e.target.value)}
                    placeholder="https://github.com/..."
                    required={inputType === 'github'}
                    className="minimal-input"
                  />
                </div>
              )}

              <button 
                type="submit" 
                disabled={loading || (inputType === 'file' && !file) || (inputType === 'github' && !githubUrl)}
                className="minimal-button w-full"
              >
                {loading ? 'Processing...' : 'Generate Docs'}
              </button>
            </form>
          </div>
        </div>

        {/* Results Panel */}
        <div className="lg:col-span-8">
          <div className="minimal-card h-full min-h-[500px] flex flex-col overflow-hidden">
            <div className="px-6 py-4 border-b border-[var(--border)] flex justify-between items-center bg-[var(--surface-hover)]">
              <h3 className="font-medium text-sm">Preview</h3>
              {result && (
                <button className="text-xs font-medium hover:opacity-70 transition-opacity">
                  Copy
                </button>
              )}
            </div>
            
            <div className="flex-1 p-6 overflow-auto">
              {loading ? (
                <div className="h-full flex flex-col items-center justify-center text-neutral-400 space-y-3">
                  <div className="w-5 h-5 border-2 border-neutral-300 border-t-neutral-800 rounded-full animate-spin dark:border-neutral-600 dark:border-t-neutral-300"></div>
                  <p className="text-sm">Analyzing code...</p>
                </div>
              ) : result ? (
                <div className="prose dark:prose-invert max-w-none prose-sm">
                  <pre className="whitespace-pre-wrap text-sm font-mono bg-transparent p-0 m-0 border-none">
                    {result}
                  </pre>
                </div>
              ) : (
                <div className="h-full flex items-center justify-center text-sm text-neutral-400">
                  <p>Output will appear here.</p>
                </div>
              )}
            </div>
          </div>
        </div>
        
      </main>
    </div>
  );
}
