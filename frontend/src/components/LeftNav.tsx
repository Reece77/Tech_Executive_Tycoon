import { Link, useLocation } from 'react-router';
import { useUnlockedKeys } from '../hooks/onboarding';
import { destinationOf, hotkeyOf, screenOf, sideGroups } from '../lib/nav';

// The side bar (M29, 42.4; M64, docs/ui/navigation.md): 30 destinations in 7 groups, each group
// with its G + letter key. A destination links to its first open tab; the destination on screen
// lists its open tabs beneath it. Locked screens are hidden (42.1) until they unlock or Settings'
// Show everything is on; a destination with no open tab, and a group with none, are left out.
export function LeftNav({
  saveId,
  unread,
  onSearch,
}: {
  saveId: string;
  unread: number;
  onSearch?: () => void;
}) {
  const unlocked = useUnlockedKeys(saveId);
  const { pathname } = useLocation();
  const here = pathname.replace(`/game/${saveId}/`, '');
  const active = destinationOf(here)?.key;
  const screen = screenOf(here)?.path;
  return (
    <nav className="tst-nav" aria-label="Game screens">
      {onSearch && (
        <button
          type="button"
          className="tst-navlink"
          onClick={onSearch}
          data-testid="palette-open"
          style={{
            border: '1px solid var(--tst-rule)',
            background: 'transparent',
            cursor: 'pointer',
          }}
        >
          Go to…
          <span className="tst-muted" style={{ marginLeft: 'auto', fontSize: 11 }}>
            Ctrl+K
          </span>
        </button>
      )}
      {sideGroups(unlocked).map((group) => (
        <div key={group.key} className="tst-navgroup" data-testid={`nav-group-${group.key}`}>
          <div
            className="tst-navgroup-title"
            aria-hidden="true"
            style={{ display: 'flex', justifyContent: 'space-between' }}
          >
            <span>{group.label}</span>
            <span title={`G then ${group.letter}`} style={{ letterSpacing: 0 }}>
              G {group.letter}
            </span>
          </div>
          {group.destinations.map((d) => {
            const key = hotkeyOf(d.path);
            const isActive = d.key === active;
            return (
              <div key={d.key}>
                <Link
                  to={`/game/${saveId}/${d.path}`}
                  className="tst-navlink"
                  aria-current={isActive ? 'page' : undefined}
                  data-testid={`nav-${d.path.replace('/', '-')}`}
                >
                  <span
                    className="tst-key"
                    style={key ? undefined : { visibility: 'hidden' }}
                    aria-hidden={key ? undefined : true}
                  >
                    {key ?? '0'}
                  </span>
                  {d.label}
                  {d.key === 'inbox' && unread > 0 && (
                    <span
                      className="tst-num"
                      data-testid="unread-count"
                      aria-label={`${unread} unread`}
                      style={{
                        marginLeft: 'auto',
                        fontSize: 12,
                        background: 'var(--tst-accent)',
                        color: 'var(--tst-bg)',
                        borderRadius: 9,
                        padding: '0 7px',
                      }}
                    >
                      {unread}
                    </span>
                  )}
                </Link>
                {isActive && d.open.length > 1 && (
                  <div aria-label={`${d.label} tabs`} role="group">
                    {d.open.map((t) => (
                      <Link
                        key={t.path}
                        to={`/game/${saveId}/${t.path}`}
                        className="tst-navlink tst-navtab"
                        aria-current={
                          t.path === screen ||
                          (t.path === d.path && screen === `${t.path}/statements`)
                            ? 'page'
                            : undefined
                        }
                        data-testid={`nav-tab-${t.path.replace(/\//g, '-')}`}
                      >
                        {t.label}
                      </Link>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      ))}
    </nav>
  );
}
