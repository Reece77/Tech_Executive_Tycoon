import { BrowserRouter, Navigate, Route, Routes } from 'react-router';
import { DesktopPrompts } from './components/DesktopPrompts';
import { NotFound, NumericIds } from './components/NotFound';
import { AchievementsScreen } from './screens/AchievementsScreen';
import { ScenariosScreen } from './screens/ScenariosScreen';
import { EditorScreen } from './screens/EditorScreen';
import { AutomationScreen } from './screens/AutomationScreen';
import { DataEditorScreen } from './screens/DataEditorScreen';
import { CompetitorsScreen } from './screens/CompetitorsScreen';
import { IntelligenceScreen } from './screens/IntelligenceScreen';
import { FamilyScreen } from './screens/FamilyScreen';
import { FinanceScreen } from './screens/FinanceScreen';
import { GameLayout } from './screens/GameLayout';
import { GameOverScreen } from './screens/GameOverScreen';
import { GuideScreen } from './screens/GuideScreen';
import { HistoryScreen } from './screens/HistoryScreen';
import { EventRedirect, InboxScreen } from './screens/InboxScreen';
import { ExplorationScreen } from './screens/ExplorationScreen';
import { RefineriesScreen } from './screens/RefineriesScreen';
import { FabsScreen } from './screens/FabsScreen';
import { MinesScreen } from './screens/MinesScreen';
import { HardwareScreen } from './screens/HardwareScreen';
import { InfrastructureScreen } from './screens/InfrastructureScreen';
import { MainMenu } from './screens/MainMenu';
import { MarketScreen } from './screens/MarketScreen';
import { NewGameScreen } from './screens/NewGameScreen';
import { OfficesScreen } from './screens/OfficesScreen';
import { ResearchScreen } from './screens/ResearchScreen';
import { OrgScreen } from './screens/OrgScreen';
import { OverviewScreen } from './screens/OverviewScreen';
import { PeopleScreen } from './screens/PeopleScreen';
import { PersonScreen } from './screens/PersonScreen';
import { DestinationIndex, FinanceTabRedirect, Moved } from './components/Redirects';
import { ALIASES, REDIRECTS } from './lib/nav';
import { PressScreen } from './screens/PressScreen';
import { ProductScreen } from './screens/ProductScreen';
import { ProductsScreen } from './screens/ProductsScreen';
import { RecruitmentScreen } from './screens/RecruitmentScreen';
import { RankingsScreen } from './screens/RankingsScreen';
import { RivalScreen } from './screens/RivalScreen';
import { SavesScreen } from './screens/SavesScreen';
import { SettingsScreen } from './screens/SettingsScreen';
import { WorldNewsScreen } from './screens/WorldNewsScreen';
import { EquipmentScreen } from './screens/EquipmentScreen';
import { PlatformsScreen } from './screens/PlatformsScreen';
import { PowerPlantScreen, PowerScreen } from './screens/PowerScreen';
import { VehicleCarScreen, VehiclesScreen } from './screens/VehiclesScreen';
import { MedicalScreen } from './screens/MedicalScreen';
import { PharmaPlantScreen, PharmaProgrammeScreen, PharmaScreen } from './screens/PharmaScreen';
import { RoboticsScreen } from './screens/RoboticsScreen';
import { MobilityScreen } from './screens/MobilityScreen';
import { SpaceScreen } from './screens/SpaceScreen';
import { GamesScreen, SocialScreen, StreamingScreen, StudioScreen } from './screens/MediaScreens';
import {
  ScoutingScreen,
  ShortlistScreen,
  TrainingScreen,
  UniversitiesScreen,
} from './screens/TalentScreens';
import { TelecomScreen } from './screens/TelecomScreen';
import {
  BankScreen,
  CurrencyScreen,
  InsuranceScreen,
  PaymentsScreen,
} from './screens/FinserviceScreens';
import { GovernmentScreen } from './screens/GovernmentScreen';
import { RegulationScreen } from './screens/RegulationScreen';
import { WorldScreen } from './screens/WorldScreen';

export default function App() {
  return (
    <BrowserRouter>
      <DesktopPrompts />
      <Routes>
        <Route path="/" element={<MainMenu />} />
        <Route path="/new" element={<NewGameScreen />} />
        <Route path="/achievements" element={<AchievementsScreen />} />
        <Route path="/scenarios" element={<ScenariosScreen />} />
        <Route path="/editor" element={<EditorScreen />} />
        <Route path="/mods" element={<DataEditorScreen />} />
        <Route path="/saves" element={<MainMenu />} />
        <Route path="/game/:saveId/over" element={<GameOverScreen />} />
        <Route path="/game/:saveId" element={<GameLayout />}>
          <Route index element={<Navigate to="inbox" replace />} />
          {/* One route, so opening a message (M7c deep link) keeps the folder filter. */}
          <Route
            path="inbox/:itemId?"
            element={
              <NumericIds params={['itemId']}>
                <InboxScreen />
              </NumericIds>
            }
          />
          <Route
            path="events/:eventId"
            element={
              <NumericIds params={['eventId']}>
                <EventRedirect />
              </NumericIds>
            }
          />
          <Route path="overview" element={<OverviewScreen />} />
          <Route path="press" element={<PressScreen />} />
          <Route path="people" element={<PeopleScreen />} />
          <Route path="people/family" element={<FamilyScreen />} />
          <Route
            path="people/:personId"
            element={
              <NumericIds params={['personId']}>
                <PersonScreen />
              </NumericIds>
            }
          />
          <Route path="recruitment" element={<RecruitmentScreen />} />
          <Route path="recruitment/scouting" element={<ScoutingScreen />} />
          <Route path="recruitment/shortlist" element={<ShortlistScreen />} />
          <Route path="recruitment/universities" element={<UniversitiesScreen />} />
          <Route path="recruitment/training" element={<TrainingScreen />} />
          <Route path="org" element={<OrgScreen />} />
          <Route path="org/offices" element={<OfficesScreen />} />
          <Route path="products" element={<ProductsScreen />} />
          <Route path="products/research" element={<ResearchScreen />} />
          <Route
            path="products/:productId"
            element={
              <NumericIds params={['productId']}>
                <ProductScreen />
              </NumericIds>
            }
          />
          {/* M66: the map's paths (docs/ui/navigation.md); the old ones redirect, below. */}
          <Route path="markets" element={<MarketScreen />} />
          <Route path="markets/:category" element={<MarketScreen />} />
          <Route path="hardware" element={<HardwareScreen />} />
          <Route path="cloud" element={<InfrastructureScreen />} />
          <Route path="vehicles" element={<DestinationIndex destination="vehicles" />} />
          <Route path="vehicles/cars" element={<VehiclesScreen />} />
          <Route
            path="vehicles/cars/:productId"
            element={
              <NumericIds params={['productId']}>
                <VehicleCarScreen />
              </NumericIds>
            }
          />
          <Route path="vehicles/mobility" element={<MobilityScreen />} />
          <Route path="vehicles/robotics" element={<RoboticsScreen />} />
          <Route path="space" element={<SpaceScreen />} />
          <Route path="telecom" element={<TelecomScreen />} />
          <Route path="finserv" element={<DestinationIndex destination="finserv" />} />
          <Route path="finserv/bank" element={<BankScreen />} />
          <Route path="finserv/payments" element={<PaymentsScreen />} />
          <Route path="finserv/insurance" element={<InsuranceScreen />} />
          <Route path="media" element={<DestinationIndex destination="media" />} />
          <Route path="media/studio" element={<StudioScreen />} />
          <Route path="media/streaming" element={<StreamingScreen />} />
          <Route path="media/games" element={<GamesScreen />} />
          <Route path="media/social" element={<SocialScreen />} />
          <Route path="health" element={<DestinationIndex destination="health" />} />
          <Route path="health/medical" element={<MedicalScreen />} />
          <Route path="health/pharma" element={<PharmaScreen />} />
          <Route
            path="health/pharma/programme/:programmeId"
            element={
              <NumericIds params={['programmeId']}>
                <PharmaProgrammeScreen />
              </NumericIds>
            }
          />
          <Route
            path="health/pharma/plant/:plantId"
            element={
              <NumericIds params={['plantId']}>
                <PharmaPlantScreen />
              </NumericIds>
            }
          />
          <Route path="government" element={<GovernmentScreen />} />
          <Route path="resources" element={<DestinationIndex destination="resources" />} />
          <Route path="resources/exploration" element={<ExplorationScreen />} />
          <Route path="resources/mines" element={<MinesScreen />} />
          <Route path="resources/refineries" element={<RefineriesScreen />} />
          <Route path="chips" element={<DestinationIndex destination="chips" />} />
          <Route path="chips/fabs" element={<FabsScreen />} />
          <Route path="chips/equipment" element={<EquipmentScreen />} />
          <Route path="power" element={<PowerScreen />} />
          <Route
            path="power/plants/:facilityId"
            element={
              <NumericIds params={['facilityId']}>
                <PowerPlantScreen />
              </NumericIds>
            }
          />
          <Route path="finance" element={<FinanceScreen tab="statements" />} />
          <Route path="finance/statements" element={<FinanceScreen tab="statements" />} />
          <Route path="finance/divisions" element={<FinanceScreen tab="divisions" />} />
          <Route path="finance/currency" element={<CurrencyScreen />} />
          <Route path="finance/:tab" element={<FinanceTabRedirect />} />
          <Route path="capital" element={<DestinationIndex destination="capital" />} />
          <Route path="capital/captable" element={<FinanceScreen tab="captable" />} />
          <Route path="capital/fundraising" element={<FinanceScreen tab="fundraising" />} />
          <Route path="capital/debt" element={<FinanceScreen tab="debt" />} />
          <Route path="capital/stock" element={<FinanceScreen tab="stock" />} />
          <Route path="board" element={<FinanceScreen tab="board" />} />
          <Route path="board/meetings" element={<FinanceScreen tab="meetings" />} />
          <Route path="group" element={<FinanceScreen tab="group" />} />
          <Route path="group/deals" element={<FinanceScreen tab="deals" />} />
          <Route path="group/conglomerate" element={<FinanceScreen tab="conglomerate" />} />
          <Route path="competitors" element={<CompetitorsScreen />} />
          <Route path="competitors/intelligence" element={<IntelligenceScreen />} />
          <Route path="competitors/rankings" element={<RankingsScreen />} />
          <Route path="competitors/news" element={<WorldNewsScreen />} />
          <Route
            path="competitors/:rivalId"
            element={
              <NumericIds params={['rivalId']}>
                <RivalScreen />
              </NumericIds>
            }
          />
          <Route path="platforms" element={<PlatformsScreen />} />
          <Route path="regulation" element={<RegulationScreen />} />
          <Route path="world" element={<WorldScreen />} />
          <Route path="automation" element={<AutomationScreen />} />
          <Route path="settings" element={<SettingsScreen />} />
          <Route path="saves" element={<SavesScreen />} />
          <Route path="history" element={<HistoryScreen />} />
          <Route path="history/:tab" element={<HistoryScreen />} />
          <Route path="guide/:guideKey?" element={<GuideScreen />} />
          {Object.entries(REDIRECTS).map(([from, to]) => (
            <Route key={from} path={from} element={<Moved to={to} />} />
          ))}
          {Object.entries(ALIASES).map(([from, to]) => (
            <Route key={from} path={from} element={<Moved to={to} />} />
          ))}
          <Route path="*" element={<NotFound />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
