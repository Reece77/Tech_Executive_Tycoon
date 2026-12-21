import { Alert, Button, TextInput } from '@mantine/core';
import { useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router';
import { LoadError, Loading } from '../../components/ScreenState';
import { useCreateSave, type Scenario } from '../../hooks/api';
import { useTutorial, type Chapter } from '../../hooks/tutorial';
import { toSaveSlug } from '../../lib/slug';

// The new game's three ways in (M65): the tutorial campaign, a guided game (first-unlock
// cards, Getting started and What next) and expert (no cards and no coach; Guides and Explain
// stay). Which chapters are open and every word of them come from the API.

export type Way = 'tutorial' | 'guided' | 'expert';

const WAYS: { key: Way; label: string; text: string }[] = [
  {
    key: 'tutorial',
    label: 'Tutorial',
    text: 'Five short chapters, each with a goal, a deadline and a coach: found a company, raise, fight a rival, go public and buy a company.',
  },
  {
    key: 'guided',
    label: 'Guided',
    text: 'The full game, with a checklist for your first year and a card explaining each system the first time it opens.',
  },
  {
    key: 'expert',
    label: 'Expert',
    text: 'The full game with no cards and no checklist. Guides and Explain stay a click away.',
  },
];

export function WayIn({ value, onChange }: { value: Way; onChange: (way: Way) => void }) {
  return (
    <div
      role="group"
      aria-label="How you start"
      style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(min(240px, 100%), 1fr))',
        gap: 10,
        marginBottom: 16,
      }}
    >
      {WAYS.map((w) => (
        <button
          key={w.key}
          type="button"
          className="tst-card"
          aria-pressed={value === w.key}
          onClick={() => onChange(w.key)}
          data-testid={`way-${w.key}`}
        >
          <span style={{ fontWeight: 600, fontSize: 15 }}>{w.label}</span>
          <span className="tst-muted" style={{ fontSize: 13, lineHeight: 1.45 }}>
            {w.text}
          </span>
        </button>
      ))}
    </div>
  );
}

/** The tutorial's chapter picker and start: a company name and a chapter that is open. */
export function TutorialStart({ scenarios }: { scenarios: Scenario[] }) {
  const tutorial = useTutorial();
  const navigate = useNavigate();
  const create = useCreateSave();
  const [companyName, setCompanyName] = useState('');
  const [picked, setPicked] = useState<string | null>(null);
  if (tutorial.isPending) return <Loading />;
  if (tutorial.error)
    return (
      <LoadError
        title="Could not load the tutorial"
        error={tutorial.error}
        onRetry={() => void tutorial.refetch()}
      />
    );
  const chapters = tutorial.data.chapters;
  const firstOpen = chapters.find((c) => c.unlocked && !c.completed) ?? chapters[0];
  const chosen = chapters.find((c) => c.key === (picked ?? firstOpen?.key));
  const slug = toSaveSlug(companyName);
  // the chapter brings its own start; the background here is only the form's required field
  const background = scenarios.find((s) => s.selectable)?.id ?? '';
  const canStart = slug !== '' && chosen !== undefined && chosen.unlocked && !create.isPending;

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    if (!canStart || !chosen) return;
    create.mutate(
      {
        name: slug,
        company_name: companyName.trim(),
        scenario: background,
        tutorial: chosen.key,
        help_level: 'guided',
      },
      { onSuccess: (save) => void navigate(`/game/${save.save_id}`) },
    );
  };

  return (
    <form
      onSubmit={onSubmit}
      style={{ display: 'flex', flexDirection: 'column', gap: 16 }}
      data-testid="tutorial-start"
    >
      <section className="tst-panel" aria-label="Chapters" style={{ padding: '16px 18px' }}>
        <h2 className="tst-ptitle" style={{ marginTop: 0 }}>
          Chapters
        </h2>
        <div style={{ display: 'grid', gap: 8 }}>
          {chapters.map((c) => (
            <ChapterCard
              key={c.key}
              chapter={c}
              selected={chosen?.key === c.key}
              onSelect={() => setPicked(c.key)}
            />
          ))}
        </div>
        <p className="tst-muted" style={{ margin: '10px 0 0', fontSize: 12 }}>
          Completing a chapter opens the next and earns its achievement
          {tutorial.data.graduate.earned ? ', and you have earned Graduate.' : '.'} Each chapter
          starts from its own prepared company, so it can be played alone.
        </p>
      </section>
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'flex-end', gap: 16 }}>
        <TextInput
          style={{ flex: '1 1 260px' }}
          label="Company name"
          value={companyName}
          onChange={(e) => setCompanyName(e.currentTarget.value)}
          description={slug ? `Save file: ${slug}` : undefined}
          maxLength={80}
          required
          data-testid="tutorial-company-name"
        />
        <Button
          type="submit"
          size="lg"
          h={48}
          px={32}
          disabled={!canStart}
          loading={create.isPending}
          data-testid="tutorial-start-button"
        >
          {chosen ? `Start ${chosen.label}` : 'Start'}
        </Button>
      </div>
      {create.error && (
        <Alert color="red" title="Could not start the chapter" role="alert">
          {create.error.message}
        </Alert>
      )}
    </form>
  );
}

function ChapterCard({
  chapter,
  selected,
  onSelect,
}: {
  chapter: Chapter;
  selected: boolean;
  onSelect: () => void;
}) {
  return (
    <button
      type="button"
      className="tst-card"
      aria-pressed={selected}
      disabled={!chapter.unlocked}
      onClick={onSelect}
      data-testid={`chapter-${chapter.key}`}
    >
      <span style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
        <span style={{ fontWeight: 600 }}>
          {chapter.number}. {chapter.label}
        </span>
        <span className="tst-muted" style={{ fontSize: 12 }}>
          {chapter.completed
            ? `Completed · ${chapter.achievement.label}`
            : chapter.unlocked
              ? `Open · ${chapter.year}`
              : 'Complete the chapter before it'}
        </span>
      </span>
      <span className="tst-muted" style={{ fontSize: 13, lineHeight: 1.45 }}>
        {chapter.description}
      </span>
      <span style={{ fontSize: 13 }}>
        Goal: {chapter.goal}, by {chapter.deadline_label}.
      </span>
    </button>
  );
}
