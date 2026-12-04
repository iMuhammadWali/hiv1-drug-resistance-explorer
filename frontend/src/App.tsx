import {Theme} from '@astryxdesign/core/theme';

import {ExplorerPage} from './pages/ExplorerPage';
import {defaultThemeSlug, themeModes, themes} from './astryx-themes';

export default function App() {
  return (
    <Theme
      theme={themes[defaultThemeSlug]}
      mode={themeModes[defaultThemeSlug] ?? 'light'}>
      <ExplorerPage />
    </Theme>
  );
}
