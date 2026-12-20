/// <reference types="node" />
// M66 sub-task 3 (docs/tasks/M66-screen-consolidation.md): every screen looks like one game.
// Each file of each destination group is held to the shared pieces (docs/ui/components.md):
// PageLayout (or ScreenPage, its map-aware form), the table toolbar with saved views, the shared
// states and every number through format.ts. `PENDING` lists the groups not yet moved; it is
// empty when M66 is done.
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative, resolve } from 'node:path';
import { describe, expect, it } from 'vitest';

const SRC = resolve(__dirname, '..');

function files(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return name === 'api' ? [] : files(path);
    return /\.tsx?$/.test(name) && !/\.test\./.test(name) ? [path] : [];
  });
}

const rel = (f: string) => relative(SRC, f).replace(/\\/g, '/');
const ALL = files(join(SRC, 'screens'))
  .concat(files(join(SRC, 'components')))
  .map(rel);

// The screens of each destination group, and the components only they use.
const GROUPS: Record<string, readonly string[]> = {
  desk: [
    'screens/InboxScreen.tsx',
    'screens/OverviewScreen.tsx',
    'screens/PressScreen.tsx',
    'screens/AutomationScreen.tsx',
    'screens/HistoryScreen.tsx',
    'screens/SettingsScreen.tsx',
    'screens/SavesScreen.tsx',
    'screens/GuideScreen.tsx',
    'screens/MainMenu.tsx',
    'screens/NewGameScreen.tsx',
    'screens/AchievementsScreen.tsx',
    'screens/ScenariosScreen.tsx',
    'screens/CustomScenarios.tsx',
    'screens/EditorScreen.tsx',
    'screens/DataEditorScreen.tsx',
    'screens/GameOverScreen.tsx',
    'screens/onboarding/CoachPanel.tsx',
    'screens/onboarding/CoachStrip.tsx',
    'screens/onboarding/FirstUnlockCard.tsx',
    'screens/onboarding/WayIn.tsx',
    'components/ChallengePicker.tsx',
    'components/CooPanel.tsx',
    'components/ShortcutHelp.tsx',
    'components/FounderPanels.tsx',
    'components/PressPanels.tsx',
    'components/OnboardingPanels.tsx',
    'components/CampaignEndPanel.tsx',
    'components/ExitChoicePanel.tsx',
    'components/ScenarioScorePanel.tsx',
    'components/SandboxContinuePanel.tsx',
    'components/TalkRoom.tsx',
    'components/EventCard.tsx',
    'components/CashChart.tsx',
    'components/FamilyTab.tsx',
  ],
  people: [
    'screens/PeopleScreen.tsx',
    'screens/FamilyScreen.tsx',
    'screens/PersonScreen.tsx',
    'screens/FormerProfile.tsx',
    'screens/RecruitmentScreen.tsx',
    'screens/TalentScreens.tsx', // M70
    'screens/OrgScreen.tsx',
    'screens/OfficesScreen.tsx',
    'components/CareerPanel.tsx',
    'components/CitiesTable.tsx',
    'components/HiringPlans.tsx',
    'components/LearnedPanel.tsx',
    'components/ScaleupPanels.tsx',
    'components/ChemistryTable.tsx',
    'components/OneToOnePanel.tsx',
    'components/OwnerRecord.tsx',
    'components/Relationships.tsx',
    'components/ReplacePanel.tsx',
    'components/PersonOrg.tsx',
    'components/OrgNode.tsx',
    'components/WorksOn.tsx',
    'components/CeoSeat.tsx',
  ],
  products: [
    'screens/ProductsScreen.tsx',
    'screens/ProductScreen.tsx',
    'screens/ResearchScreen.tsx',
    'screens/MarketScreen.tsx',
    'screens/CommoditiesTab.tsx',
    'screens/HardwareScreen.tsx',
    'screens/InfrastructureScreen.tsx',
    'components/EraTimeline.tsx',
    'components/NodeTimeline.tsx',
    'components/ExportPanel.tsx',
    'components/PlatformSection.tsx',
    'components/RegionsPanel.tsx',
    'components/SitingPanel.tsx',
    'components/MarketTable.tsx',
    'components/SegmentTable.tsx',
    'components/MedicalSection.tsx',
  ],
  industries: [
    'screens/VehiclesScreen.tsx',
    'screens/MobilityScreen.tsx',
    'screens/RoboticsScreen.tsx',
    'screens/SpaceScreen.tsx',
    'screens/TelecomScreen.tsx',
    'screens/FinserviceScreens.tsx',
    'screens/MediaScreens.tsx',
    'screens/MedicalScreen.tsx',
    'screens/PharmaScreen.tsx',
    'screens/GovernmentScreen.tsx',
  ],
  chain: [
    'screens/ExplorationScreen.tsx',
    'screens/MinesScreen.tsx',
    'screens/RefineriesScreen.tsx',
    'screens/FabsScreen.tsx',
    'screens/EquipmentScreen.tsx',
    'screens/PowerScreen.tsx',
  ],
  finance: [
    'screens/FinanceScreen.tsx',
    ...ALL.filter((f) => f.startsWith('screens/finance/')),
    'components/CapTable.tsx',
    'components/CredibilityTile.tsx',
    'components/DilutionPreview.tsx',
    'components/IpoPanel.tsx',
    'components/MeetingRoom.tsx',
    'components/StatementTable.tsx',
    'components/BoardMemberCard.tsx',
    'components/MacroStrip.tsx',
  ],
  world: [
    'screens/CompetitorsScreen.tsx',
    'screens/IntelligenceScreen.tsx',
    'screens/RankingsScreen.tsx',
    'screens/WorldNewsScreen.tsx',
    'screens/RivalScreen.tsx',
    'screens/PlatformsScreen.tsx',
    'screens/RegulationScreen.tsx',
    'screens/WorldScreen.tsx',
    'components/InvestmentsTab.tsx',
    'components/WorldCompanyPanel.tsx',
    'components/RivalDealPanel.tsx',
    'components/RivalLeaderPanel.tsx',
  ],
};
// Groups still to move (each sub-task 3 commit removes its own). Empty at M66's end.
const PENDING = new Set<string>([]);

// Screens a route renders (App.tsx): each heads its page with PageLayout or ScreenPage.
const app = readFileSync(join(SRC, 'App.tsx'), 'utf8');
const routed = new Set(
  [...app.matchAll(/import \{([^}]+)\} from '\.\/screens\/([\w/]+)'/g)].map(
    (m) => `screens/${m[2]}.tsx`,
  ),
);
routed.delete('screens/GameLayout.tsx');

/** The rules a moved file keeps, each with the lines that break it. */
function breaches(file: string): string[] {
  const text = readFileSync(join(SRC, file), 'utf8');
  const lines = text.split('\n');
  const out: string[] = [];
  lines.forEach((line, i) => {
    const at = `${file}:${i + 1}`;
    if (/\.toFixed\(|\.toLocaleString\(/.test(line)) out.push(`${at} local number format`);
    // M71 (review 12 A56): a ratio reads "1.04×" (formatRatio), never "×1.04"
    if (/×\$?\{format/.test(line)) out.push(`${at} a ratio written ×x`);
    // M71 (review 12 A56): the names that slipped through (price, qty, index, millions) too
    if (
      /^(export )?(const|function) (pct|fmt\w*|bp|money\w*|percent\w*|price|qty|index|millions|upTo|trimZeros)\b/.test(
        line,
      )
    )
      out.push(`${at} local formatter`);
    if (/<table\b/.test(line) && !file.endsWith('DataTable.tsx'))
      out.push(`${at} hand-written table`);
    if (/ScreenTitle/.test(line)) out.push(`${at} old page header`);
    if (/←/.test(line)) out.push(`${at} a back link the breadcrumbs repeat`);
    if (/<Alert[^>]*color="blue"/.test(line)) out.push(`${at} an Alert as an empty state`);
  });
  for (const m of text.matchAll(/useTable\(\{[\s\S]*?\}\)/g))
    if (!m[0].includes('tableProps')) out.push(`${file} a table without saved views`);
  if (routed.has(file) && !/<(PageLayout|ScreenPage)\b/.test(text))
    out.push(`${file} a routed screen without PageLayout`);
  return out;
}

describe('M66: every screen on the shared pieces', () => {
  it('assigns every screen file to a group', () => {
    const grouped = new Set(Object.values(GROUPS).flat());
    for (const f of ALL.filter((x) => x.startsWith('screens/') && x !== 'screens/GameLayout.tsx'))
      expect(grouped.has(f), f).toBe(true);
    for (const f of grouped) expect(ALL.includes(f), f).toBe(true);
  });

  for (const [group, list] of Object.entries(GROUPS)) {
    // M66_GROUP=<group> checks a pending group while it is being moved
    it.skipIf(PENDING.has(group) && process.env.M66_GROUP !== group)(
      `${group}: PageLayout, toolbar, states, format.ts`,
      () => {
        expect(list.flatMap(breaches)).toEqual([]);
      },
    );
  }

  it('the shared components follow the same rules', () => {
    const grouped = new Set(Object.values(GROUPS).flat());
    const shared = ALL.filter((f) => f.startsWith('components/') && !grouped.has(f));
    if (PENDING.size > 0) return; // the shell moves last
    expect(shared.flatMap(breaches)).toEqual([]);
  });

  it('every failed load offers Try again', () => {
    for (const f of ALL) {
      const text = readFileSync(join(SRC, f), 'utf8');
      for (const m of text.matchAll(/<LoadError\b[^>]*?\/>/gs))
        if (!m[0].includes('error={null}')) expect(m[0], f).toContain('onRetry');
    }
  });
});
