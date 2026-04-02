'use client';

import { Sun, Moon, Monitor } from 'lucide-react';
import clsx from 'clsx';
import { useUIStore, Theme } from '@/stores/uiStore';

const themes: { value: Theme; icon: typeof Sun; label: string }[] = [
  { value: 'light', icon: Sun, label: 'Light' },
  { value: 'dark', icon: Moon, label: 'Dark' },
  { value: 'system', icon: Monitor, label: 'System' },
];

export default function ThemeToggle() {
  const { theme, setTheme } = useUIStore();

  return (
    <div className="flex rounded-xl border border-surface-800/60 bg-surface-900/50 p-1">
      {themes.map((t) => (
        <button
          key={t.value}
          onClick={() => setTheme(t.value)}
          className={clsx(
            'flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition',
            theme === t.value
              ? 'bg-surface-800 text-surface-100 shadow-sm'
              : 'text-surface-500 hover:text-surface-300'
          )}
          title={t.label}
        >
          <t.icon className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">{t.label}</span>
        </button>
      ))}
    </div>
  );
}