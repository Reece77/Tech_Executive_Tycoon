import type { ComponentProps } from 'react';
import { useDestinationTabs } from '../hooks/useDestinationTabs';
import { PageLayout } from './PageLayout';

// M66: PageLayout for a screen on the map (docs/ui/navigation.md): the title is its
// destination's name and the tabs are the destination's open tabs (M29's unlocking), each its
// own URL, so every screen reads the same tabs the side bar shows. Display only.

type LayoutProps = ComponentProps<typeof PageLayout>;

/** PageLayout with the destination's title and tabs filled in; any prop can be given instead. */
export function ScreenPage({
  title,
  tabTestIds,
  keepTabs,
  ...props
}: Omit<LayoutProps, 'title'> & {
  title?: LayoutProps['title'];
  tabTestIds?: Readonly<Record<string, string>>;
  keepTabs?: readonly string[];
}) {
  const { destination, tabs, activeTab } = useDestinationTabs(tabTestIds, keepTabs);
  return (
    <PageLayout
      title={title ?? destination?.label ?? ''}
      tabs={props.tabs ?? tabs}
      activeTab={props.activeTab ?? activeTab}
      tabsLabel={props.tabsLabel ?? destination?.label}
      {...props}
    />
  );
}
