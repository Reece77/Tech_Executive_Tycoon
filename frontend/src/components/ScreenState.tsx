import { Alert, Button, Center, Loader } from '@mantine/core';
import type { CSSProperties, ReactNode } from 'react';

/** Loading and error states shared by every screen. */
export function Loading({ label = 'Loading' }: { label?: string }) {
  return (
    <Center h={200} aria-busy="true" aria-label={label}>
      <Loader />
    </Center>
  );
}

/** A failed load: what failed, the server's message, and (M64) Try again when the screen can
 * refetch. */
export function LoadError({
  title,
  error,
  onRetry,
}: {
  title: string;
  error: Error | null;
  onRetry?: () => void;
}) {
  return (
    <Alert color="red" title={title} role="alert">
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 }}>
        <span>{error?.message ?? 'Unknown error'}</span>
        {onRetry && (
          <Button size="compact-sm" variant="white" color="red" onClick={onRetry}>
            Try again
          </Button>
        )}
      </div>
    </Alert>
  );
}

/** M64: an empty state that says what is missing and what to do about it (docs/ui/components.md):
 * one line of title, an optional sentence, and an optional action. */
export function EmptyState({
  title,
  children,
  action,
  testId,
}: {
  title: string;
  children?: ReactNode;
  action?: ReactNode;
  testId?: string;
}) {
  return (
    <div className="tst-empty" data-testid={testId ?? 'empty-state'}>
      <strong>{title}</strong>
      {children && <span>{children}</span>}
      {action && <div>{action}</div>}
    </div>
  );
}

export function Panel({
  title,
  children,
  label,
  style,
  action,
  testId,
}: {
  title?: string;
  label?: string;
  children: ReactNode;
  style?: CSSProperties;
  action?: ReactNode;
  testId?: string;
}) {
  return (
    <section className="tst-panel" aria-label={label ?? title} style={style} data-testid={testId}>
      {(title || action) && (
        <div style={{ display: 'flex', alignItems: 'baseline', gap: 12 }}>
          {title && <h2 className="tst-ptitle">{title}</h2>}
          {action && <div style={{ marginLeft: 'auto' }}>{action}</div>}
        </div>
      )}
      {children}
    </section>
  );
}

export function ScreenTitle({ children, aside }: { children: ReactNode; aside?: ReactNode }) {
  return (
    <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 }}>
      <h1 style={{ margin: 0, fontSize: 22, fontWeight: 600 }}>{children}</h1>
      {aside}
    </div>
  );
}
