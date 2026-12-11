import {
  Button,
  NumberInput,
  PasswordInput,
  SegmentedControl,
  Switch,
  TextInput,
} from '@mantine/core';
import { useState } from 'react';
import { useParams } from 'react-router';
import { LoadError, Loading } from '../components/ScreenState';
import { ScreenPage } from '../components/ScreenPage';
import { useLlmSettings, useSaves, useUpdateLlmSettings, type LlmSettings } from '../hooks/api';
import { useDesktop, useSetApiKey, type Desktop } from '../hooks/desktop';
import { useOnboardingSettings, useUpdateOnboardingSettings } from '../hooks/onboarding';
import { useHelpLevel, useSetHelpLevel } from '../hooks/tutorial';
import { formatCount, formatMoney } from '../lib/format';

/** Settings (M6 wireframe): AI writing (Claude or offline templates, this calendar month's
 * spend against the budget, the budget, the model ids, three counts, and what Claude can
 * and cannot see) and the game's difficulty. Never shows the API key. */
export function SettingsScreen() {
  const { saveId = '' } = useParams();
  const settings = useLlmSettings();
  const saves = useSaves();
  const desktop = useDesktop().data;
  if (settings.isPending) return <Loading />;
  if (settings.error)
    return (
      <LoadError
        title="Could not load settings"
        error={settings.error}
        onRetry={() => void settings.refetch()}
      />
    );
  const save = saves.data?.find((x) => x.save_id === saveId);
  return (
    <ScreenPage title="Settings" subtitle="AI writing, conversations, onboarding and difficulty">
      <AiWriting
        key={`${settings.data.adapter}-${settings.data.budget_cents}-${settings.data.model_events}-${settings.data.model_story}`}
        s={settings.data}
      />
      <Conversations
        key={`${settings.data.conversation_budget_cents}-${settings.data.conversation_mode}`}
        s={settings.data}
      />
      {desktop?.desktop && <ApiKey d={desktop} />}
      <Onboarding />
      {saveId && <HelpLevelPanel saveId={saveId} />}
      <section
        className="tst-panel"
        style={{ padding: '20px 24px', maxWidth: 760, marginTop: 16 }}
        aria-label="Game"
      >
        <h2 className="tst-ptitle" style={{ marginTop: 0 }}>
          Game
        </h2>
        <p style={{ margin: 0, fontSize: 14 }}>
          Difficulty: <strong>{save ? save.difficulty : '…'}</strong>.{' '}
          {desktop?.desktop ? (
            <>
              Saves are kept in <code data-testid="saves-dir">{desktop.saves_dir}</code>, one file
              per company. Version {desktop.version}.
            </>
          ) : (
            'Saves are kept in the saves folder next to the game, one file per company.'
          )}
        </p>
      </section>
    </ScreenPage>
  );
}

/** The AI writing form, seeded from the saved settings (re-keyed when they change). */
function AiWriting({ s }: { s: LlmSettings }) {
  const update = useUpdateLlmSettings();
  const [adapter, setAdapter] = useState(s.adapter);
  const [budget, setBudget] = useState(s.budget_cents);
  const [modelEvents, setModelEvents] = useState(s.model_events);
  const [modelStory, setModelStory] = useState(s.model_story);
  const pct = s.budget_cents > 0 ? Math.min(100, (s.spend_cents / s.budget_cents) * 100) : 100;
  const dirty =
    adapter !== s.adapter ||
    budget !== s.budget_cents ||
    modelEvents !== s.model_events ||
    modelStory !== s.model_story;

  return (
    <section
      className="tst-panel"
      style={{ padding: '20px 24px', maxWidth: 760 }}
      aria-label="AI writing"
    >
      <h2 className="tst-ptitle" style={{ marginTop: 0 }}>
        AI writing
      </h2>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
        <div>
          <SegmentedControl
            value={adapter}
            onChange={setAdapter}
            data={[
              { value: 'claude', label: 'Claude' },
              { value: 'templates', label: 'Offline templates' },
            ]}
            data-testid="adapter-choice"
          />
          <div className="tst-muted" style={{ fontSize: 13, marginTop: 6 }} data-testid="key-found">
            {s.key_found ? 'API key found.' : 'No API key found: events use templates.'} In use now:{' '}
            <strong data-testid="adapter-in-use">{s.in_use}</strong>.
          </div>
        </div>
        <div>
          <div style={{ fontSize: 13, marginBottom: 4 }} data-testid="ai-spend">
            {formatMoney(Math.round(s.spend_cents))} of {formatMoney(s.budget_cents)} this calendar
            month · {s.calls} calls · resets {s.reset_date}
          </div>
          <div
            role="meter"
            aria-label="AI spend this month"
            aria-valuemin={0}
            aria-valuemax={s.budget_cents}
            aria-valuenow={Math.round(s.spend_cents)}
            style={{ height: 8, background: 'var(--tst-track)', borderRadius: 4 }}
          >
            <div
              style={{
                width: `${pct}%`,
                height: 8,
                borderRadius: 4,
                background: pct >= 100 ? 'var(--tst-warn)' : 'var(--tst-accent)',
              }}
            />
          </div>
        </div>
        <NumberInput
          label="Monthly budget (dollars; 0 plays offline)"
          min={0}
          max={1000}
          decimalScale={2}
          value={budget / 100}
          onChange={(v) => setBudget(Math.round(Number(v || 0) * 100))}
          style={{ maxWidth: 240 }}
          data-testid="budget-input"
        />
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16 }}>
          <TextInput
            label="Model for events, headlines and minutes"
            value={modelEvents}
            onChange={(e) => setModelEvents(e.currentTarget.value)}
            style={{ flex: '1 1 240px' }}
          />
          <TextInput
            label="Model for storylines"
            value={modelStory}
            onChange={(e) => setModelStory(e.currentTarget.value)}
            style={{ flex: '1 1 240px' }}
          />
        </div>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 24, fontSize: 13 }}>
          <span>
            Events written by Claude: <span className="tst-num">{s.events_by_claude}</span>
          </span>
          <span>
            Rejected drafts replaced by templates:{' '}
            <span className="tst-num">{s.rejected_drafts}</span>
          </span>
          <span>
            Average cost per event:{' '}
            <span className="tst-num">
              {s.average_cost_cents === null ? '—' : `${formatCount(s.average_cost_cents, 2)}¢`}
            </span>
          </span>
        </div>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 24, fontSize: 13 }}>
          <div style={{ flex: '1 1 300px' }}>
            <strong>Claude can see</strong>
            <ul style={{ margin: '4px 0 0', paddingLeft: 18 }}>
              {s.can_see.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          </div>
          <div style={{ flex: '1 1 300px' }}>
            <strong>Claude cannot see</strong>
            <ul style={{ margin: '4px 0 0', paddingLeft: 18 }}>
              {s.cannot_see.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          </div>
        </div>
        <div>
          <Button
            h={44}
            disabled={!dirty || modelEvents === '' || modelStory === ''}
            loading={update.isPending}
            onClick={() =>
              update.mutate({
                adapter,
                monthly_budget_cents: budget,
                model_events: modelEvents,
                model_story: modelStory,
              })
            }
            data-testid="save-settings"
          >
            Save
          </Button>
          {update.error && (
            <span role="alert" style={{ color: 'var(--tst-warn)', marginLeft: 12 }}>
              {update.error.message}
            </span>
          )}
        </div>
      </div>
    </section>
  );
}

/** Conversations' own monthly cap and mode (M47, ADR-0023): over the cap, or in template mode,
 * negotiations run on labelled move buttons with the same engine. */
function Conversations({ s }: { s: LlmSettings }) {
  const update = useUpdateLlmSettings();
  const [cap, setCap] = useState(s.conversation_budget_cents);
  const [mode, setMode] = useState(s.conversation_mode);
  const dirty = cap !== s.conversation_budget_cents || mode !== s.conversation_mode;
  return (
    <section
      className="tst-panel"
      style={{ padding: '20px 24px', maxWidth: 760, marginTop: 16 }}
      aria-label="Conversations"
      data-testid="conversation-settings"
    >
      <h2 className="tst-ptitle" style={{ marginTop: 0 }}>
        Conversations
      </h2>
      <p style={{ margin: '0 0 10px', fontSize: 14 }}>
        Negotiations use Claude to read your messages and word the other side's replies, within
        their own budget; the engine decides every outcome. Now:{' '}
        <strong data-testid="conversation-in-use">{s.conversation_in_use}</strong> (
        {formatMoney(Math.round(s.conversation_spend_cents))} of{' '}
        {formatMoney(s.conversation_budget_cents)} this calendar month).
      </p>
      <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap', alignItems: 'end' }}>
        <NumberInput
          label="Monthly cap (dollars)"
          min={0}
          max={1000}
          decimalScale={2}
          value={cap / 100}
          onChange={(v) => setCap(Math.round(Number(v || 0) * 100))}
          style={{ maxWidth: 200 }}
          data-testid="conversation-cap"
        />
        <SegmentedControl
          data-testid="conversation-mode"
          value={mode}
          onChange={setMode}
          data={[
            { value: 'auto', label: 'Free text within the cap' },
            { value: 'template', label: 'Template mode' },
          ]}
        />
        <Button
          disabled={!dirty}
          loading={update.isPending}
          data-testid="save-conversation-settings"
          onClick={() =>
            update.mutate({
              adapter: s.adapter,
              monthly_budget_cents: s.budget_cents,
              model_events: s.model_events,
              model_story: s.model_story,
              conversation_budget_cents: cap,
              conversation_mode: mode,
            })
          }
        >
          Save
        </Button>
      </div>
    </section>
  );
}

/** The installed game's Anthropic API key (M58): entered once, stored in this computer's app
 * data, never shown again or sent anywhere but Anthropic. */
export function ApiKey({ d }: { d: Desktop }) {
  const save = useSetApiKey();
  const [key, setKey] = useState('');
  return (
    <section
      className="tst-panel"
      style={{ padding: '20px 24px', maxWidth: 760, marginTop: 16 }}
      aria-label="Anthropic API key"
    >
      <h2 className="tst-ptitle" style={{ marginTop: 0 }}>
        Anthropic API key
      </h2>
      <p className="tst-muted" style={{ margin: '0 0 12px', fontSize: 13 }} data-testid="key-state">
        {d.key_saved
          ? 'A key is saved on this computer. Enter a new one to replace it.'
          : 'No key saved: events use the offline templates. Paste a key to let Claude write them.'}{' '}
        The key is kept in this computer&apos;s app data, never in a save, and is not shown again.
      </p>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, alignItems: 'flex-end' }}>
        <PasswordInput
          label="API key"
          placeholder="sk-ant-…"
          value={key}
          onChange={(e) => setKey(e.currentTarget.value)}
          autoComplete="off"
          style={{ flex: '1 1 320px' }}
          data-testid="api-key-input"
        />
        <Button
          h={44}
          disabled={key.trim() === ''}
          loading={save.isPending}
          onClick={() => save.mutate(key, { onSuccess: () => setKey('') })}
          data-testid="api-key-save"
        >
          Save key
        </Button>
        {d.key_saved && (
          <Button
            h={44}
            variant="default"
            loading={save.isPending}
            onClick={() => save.mutate('')}
            data-testid="api-key-remove"
          >
            Remove key
          </Button>
        )}
      </div>
      {save.error && (
        <span role="alert" style={{ color: 'var(--tst-warn)', fontSize: 13 }}>
          {save.error.message}
        </span>
      )}
    </section>
  );
}

/** Onboarding and interruptions (M29, 42.1, 42.2, 42.4), for every save. */
function Onboarding() {
  const settings = useOnboardingSettings();
  const update = useUpdateOnboardingSettings();
  const s = settings.data;
  return (
    <section
      className="tst-panel"
      style={{ padding: '20px 24px', maxWidth: 760, marginTop: 16 }}
      aria-label="Onboarding and interruptions"
      data-testid="settings-onboarding"
    >
      <h2 className="tst-ptitle" style={{ marginTop: 0 }}>
        Onboarding and interruptions
      </h2>
      {!s ? (
        <p className="tst-muted">Loading…</p>
      ) : (
        <div style={{ display: 'grid', gap: 14 }}>
          <Switch
            label="Show everything"
            description="Every screen in the side bar from the start, instead of each appearing when it becomes relevant."
            checked={s.show_everything}
            disabled={update.isPending}
            onChange={(e) => update.mutate({ ...s, show_everything: e.currentTarget.checked })}
            data-testid="setting-show-everything"
          />
          <Switch
            label="Getting started in a new game's first year"
            description="A checklist on the Overview that ticks itself as you go; dismiss it any time."
            checked={s.guided_first_year}
            disabled={update.isPending}
            onChange={(e) => update.mutate({ ...s, guided_first_year: e.currentTarget.checked })}
            data-testid="setting-guided"
          />
          <div>
            <div style={{ fontSize: 14, marginBottom: 6 }}>What stops Continue and Holiday</div>
            <SegmentedControl
              value={s.stop_on}
              disabled={update.isPending}
              onChange={(v) =>
                update.mutate({ ...s, stop_on: v === 'critical' ? 'critical' : 'major' })
              }
              data={[
                { value: 'major', label: 'Major and critical events' },
                { value: 'critical', label: 'Critical events only' },
              ]}
              data-testid="setting-stop-on"
            />
            <p className="tst-muted" style={{ fontSize: 12, margin: '6px 0 0' }}>
              Critical events always stop the game; minor ones never do. With critical only, an
              unanswered major event takes its first choice when you press Continue, as on a
              holiday.
            </p>
          </div>
          <Switch
            label="Stop a holiday for approvals"
            description="A one-off from someone running an area (a round, a facility, a sunset) stops the holiday. Off: it waits for you and the holiday carries on."
            checked={s.stop_for_approvals ?? true}
            disabled={update.isPending}
            onChange={(e) => update.mutate({ ...s, stop_for_approvals: e.currentTarget.checked })}
            data-testid="setting-stop-for-approvals"
          />
        </div>
      )}
    </section>
  );
}

/** M65: guided or expert for this game, as chosen at New game, changeable any time. Expert hides
 * first-unlock cards, Getting started and the tutorial's coach; Guides and Explain stay. */
function HelpLevelPanel({ saveId }: { saveId: string }) {
  const level = useHelpLevel(saveId);
  const set = useSetHelpLevel(saveId);
  return (
    <section
      className="tst-panel"
      style={{ padding: '20px 24px', maxWidth: 760, marginTop: 16 }}
      aria-label="Help in this game"
      data-testid="settings-help-level"
    >
      <h2 className="tst-ptitle" style={{ marginTop: 0 }}>
        Help in this game
      </h2>
      <SegmentedControl
        value={level.data ?? 'guided'}
        disabled={level.isPending || set.isPending}
        onChange={(v) => set.mutate(v === 'expert' ? 'expert' : 'guided')}
        data={[
          { value: 'guided', label: 'Guided' },
          { value: 'expert', label: 'Expert' },
        ]}
        data-testid="setting-help-level"
      />
      <p className="tst-muted" style={{ fontSize: 12, margin: '6px 0 0' }}>
        Guided shows a card the first time each system opens, the Getting started checklist and, in
        a tutorial chapter, the coach. Expert shows none of them; Guides and Explain stay a click
        away.
      </p>
    </section>
  );
}
