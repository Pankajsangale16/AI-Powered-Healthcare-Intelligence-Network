import React from 'react';
import { useTranslation } from 'react-i18next';
import { Languages } from 'lucide-react';
import { AppLanguage, setAppLanguage } from '@/i18n';

export const LanguageSwitcher: React.FC<{ className?: string }> = ({ className = '' }) => {
  const { i18n, t } = useTranslation();
  const current = (i18n.language === 'hi' || i18n.language === 'mr' ? i18n.language : 'en') as AppLanguage;

  return (
    <div className={`inline-flex items-center gap-1.5 rounded-lg border border-border bg-card px-2.5 h-11 ${className}`}>
      <Languages className="h-4 w-4 text-primary shrink-0" />
      <select
        aria-label={t('language.label')}
        value={current}
        onChange={(e) => setAppLanguage(e.target.value as AppLanguage)}
        className="bg-transparent text-xs sm:text-sm font-medium text-foreground focus:outline-none cursor-pointer pr-1"
      >
        <option value="en" className="bg-card text-foreground">
          English
        </option>
        <option value="mr" className="bg-card text-foreground">
          मराठी
        </option>
        <option value="hi" className="bg-card text-foreground">
          हिन्दी
        </option>
      </select>
    </div>
  );
};
