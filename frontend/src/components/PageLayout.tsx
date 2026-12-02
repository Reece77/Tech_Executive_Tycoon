import type { ReactNode } from 'react';
import { Link } from 'react-router';

// M64: one page layout for every screen (docs/ui/components.md): a header with the title, a
// short subtitle and the screen's actions; tabs, each its own URL or a view switch; a summary
// strip of tiles; and the main panels with an optional side column. The breadcrumbs stay in
// the game layout above it. Display only.

export interface PageTab {
  key: string;
  label: string;
  to?: string; // a tab with its own URL (a link); without it, `onSelect` switches the view
  count?: number;
  testId?: string; // default page-tab-<key>
}

export function PageLayout({
  title,
  subtitle,
  actions,
  tabs,
  activeTab,
  onSelectTab,
  tabsLabel,
  summary,
  side,
  testId,
  children,
}: {
  title: ReactNode;
  subtitle?: ReactNode;
  actions?: ReactNode;
  tabs?: readonly PageTab[];
  activeTab?: string;
  onSelectTab?: (key: string) => void;
  tabsLabel?: string;
  summary?: ReactNode;
  side?: ReactNode;
  testId?: string;
  children: ReactNode;
}) {
  return (
    <div className="tst-page" data-testid={testId}>
      <header className="tst-page-head">
        <h1>{title}</h1>
        {subtitle && <span className="tst-page-sub">{subtitle}</span>}
        {actions && <div className="tst-page-actions">{actions}</div>}
      </header>
      {tabs && tabs.length > 0 && (
        <div role="tablist" aria-label={tabsLabel ?? 'Tabs'} className="tst-tabs">
          {tabs.map((t) => {
            const selected = t.key === activeTab;
            const body = (
              <>
                {t.label}
                {t.count !== undefined && (
                  <span className="tst-muted" style={{ marginLeft: 6, fontSize: 12 }}>
                    {t.count}
                  </span>
                )}
              </>
            );
            return t.to ? (
              <Link
                key={t.key}
                to={t.to}
                role="tab"
                aria-selected={selected}
                className="tst-tab"
                data-testid={t.testId ?? `page-tab-${t.key}`}
              >
                {body}
              </Link>
            ) : (
              <button
                key={t.key}
                type="button"
                role="tab"
                aria-selected={selected}
                className="tst-tab"
                onClick={() => onSelectTab?.(t.key)}
                data-testid={t.testId ?? `page-tab-${t.key}`}
                style={{
                  background: 'transparent',
                  borderTop: 0,
                  borderLeft: 0,
                  borderRight: 0,
                  cursor: 'pointer',
                  font: 'inherit',
                }}
              >
                {body}
              </button>
            );
          })}
        </div>
      )}
      {summary && <div className="tst-page-summary">{summary}</div>}
      <div className={side ? 'tst-page-body tst-page-body--side' : 'tst-page-body'}>
        <div className="tst-page-main">{children}</div>
        {side && <aside className="tst-page-side">{side}</aside>}
      </div>
    </div>
  );
}
