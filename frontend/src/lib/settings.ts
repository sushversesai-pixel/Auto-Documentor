import type { GenSettings } from './api';

export interface GenerationDefaults extends GenSettings {
  theme: 'light' | 'dark';
  accent: string;
  build_site: boolean;
  max_diagram_nodes: number;
  excludes: string[];
  overwrite: boolean;
  use_ai: boolean;
  ai_consent: boolean;
}

export const DEFAULT_GENERATION: GenerationDefaults = {
  theme: 'light',
  accent: 'teal',
  build_site: true,
  max_diagram_nodes: 25,
  excludes: [],
  overwrite: false,
  use_ai: false,
  ai_consent: false,
};

const KEY = 'autodoc_generation_defaults';

export function loadGenerationDefaults(): GenerationDefaults {
  try {
    const raw = localStorage.getItem(KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      return { ...DEFAULT_GENERATION, ...parsed };
    }
  } catch {
    // ignore
  }
  return { ...DEFAULT_GENERATION };
}

export function saveGenerationDefaults(settings: GenerationDefaults): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(settings));
  } catch {
    // ignore
  }
}

export function toApiSettings(settings: GenerationDefaults): GenSettings {
  return {
    excludes: settings.excludes,
    overwrite: settings.overwrite,
    theme: settings.theme,
    accent: settings.accent,
    build_site: settings.build_site,
    max_diagram_nodes: settings.max_diagram_nodes,
    use_ai: settings.use_ai,
    ai_consent: settings.ai_consent,
  };
}
