import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from '@testing-library/react-native';
import { type ReactNode } from 'react';
import { Alert, type AlertButton, View } from 'react-native';

import FavoritesRoute from '@/app/(tabs)/favorites';
import HistoryRoute from '@/app/(tabs)/history';
import WordRoute from '@/app/word/[word]';
import { createTestDatabase, type TestDatabase } from '@/core/database/testing/createTestDatabase';
import { container } from '@/core/di/container';
import { registerDependencies } from '@/core/di/registerDependencies';
import { TOKENS } from '@/core/di/tokens';

// O app inteiro usa o banco em memória, com as migrations de verdade; só a navegação e a API são falsas.
jest.mock('@/core/database/client', () => ({ database: {}, sqliteConnection: {} }));

// Módulos nativos do áudio, que não existem no Jest e não fazem parte da tarefa.
jest.mock('expo-audio', () => ({ createAudioPlayer: jest.fn(), setAudioModeAsync: jest.fn() }));
jest.mock('expo-speech', () => ({ speak: jest.fn(), stop: jest.fn() }));

const mockRouter = {
  push: jest.fn(),
  navigate: jest.fn(),
  replace: jest.fn(),
  dismissTo: jest.fn(),
  dismissAll: jest.fn(),
  back: jest.fn(),
  setParams: jest.fn(),
};
let mockWord = 'hello';
// Uma solução pode reler a lista quando a aba volta a ter foco: `refocus` avisa quem pediu.
const mockFocus = new Set<() => void>();
jest.mock('expo-router', () => ({
  get router() {
    return mockRouter;
  },
  useRouter: () => mockRouter,
  useNavigation: () => mockRouter,
  useLocalSearchParams: () => ({ word: mockWord }),
  useIsFocused: () => true,
  useFocusEffect: (effect: () => void) => {
    jest.requireActual<typeof import('react')>('react').useEffect(() => {
      mockFocus.add(effect);
      effect();
      return () => void mockFocus.delete(effect);
    }, [effect]);
  },
  Redirect: () => null,
  Link: ({ children }: { children: ReactNode }) => children,
}));

const TICK_MS = 5;
let testDatabase: TestDatabase;
let queryClient: QueryClient;
let alert: jest.SpyInstance;

const run = (sql: string) => testDatabase.sqlite.exec(sql);
const saved = (table: 'favorites' | 'history') =>
  testDatabase.sqlite.prepare(`SELECT word, user_id FROM ${table} ORDER BY word`).all();
const seed = (table: 'favorites' | 'history', words: string[]) => {
  const column = table === 'favorites' ? 'created_at' : 'viewed_at';
  words.forEach((word, position) =>
    run(
      `INSERT INTO ${table} (user_id, word, ${column}) VALUES (NULL, '${word}', ${1000 + position})`,
    ),
  );
};

const wait = () => act(() => new Promise<void>((resolve) => setTimeout(resolve, TICK_MS)));
const refocus = () => act(async () => mockFocus.forEach((effect) => effect()));

/** As abas ficam montadas atrás do detalhe, como no app. */
const App = ({ word }: { word?: string }) => {
  if (word) mockWord = word;
  return (
    <QueryClientProvider client={queryClient}>
      <View testID="historico">
        <HistoryRoute />
      </View>
      <View testID="favoritos">
        <FavoritesRoute />
      </View>
      <View testID="detalhe">{word ? <WordRoute key={word} /> : null}</View>
    </QueryClientProvider>
  );
};
const inHistory = () => within(screen.getByTestId('historico'));
const inFavorites = () => within(screen.getByTestId('favoritos'));
const inDetail = () => within(screen.getByTestId('detalhe'));

const show = async (word?: string) => {
  const view = await render(<App word={word} />);
  return {
    /** Abre outra palavra (ou fecha o detalhe) sem desmontar as abas. */
    open: async (next?: string) => {
      await wait();
      await view.rerender(<App word={next} />);
      if (next) await inDetail().findByRole('header', { name: next });
      await wait();
      await refocus();
    },
  };
};

const alertTitles = () => alert.mock.calls.map(([title]) => title as string);
const pressAlert = async (text: 'Cancel' | 'Clear') => {
  const buttons = alert.mock.calls.at(-1)?.[2] as AlertButton[] | undefined;
  const button = buttons?.find((item) => item.text === text);
  expect(button).toBeDefined();
  await act(async () => button?.onPress?.());
};

/** O destino da última navegação, venha ela por objeto ou por endereço. */
const destination = () => {
  const [target] = [
    mockRouter.push,
    mockRouter.navigate,
    mockRouter.replace,
    mockRouter.dismissTo,
  ].flatMap((method) =>
    method.mock.calls.map(([href]) => href as string | { pathname: string; params?: object }),
  );
  if (typeof target !== 'string') {
    const params = Object.entries(target?.params ?? {}).map(([key, value]) => [key, String(value)]);
    return { path: target?.pathname, params: Object.fromEntries(params) as Record<string, string> };
  }
  const url = new URL(target, 'app://lexi');
  const word = decodeURIComponent(url.pathname.split('/').at(-1) ?? '');
  const params = { word, ...Object.fromEntries(url.searchParams) } as Record<string, string>;
  return { path: target.split('?')[0], params };
};

/**
 * A ordem da lista, lida pela posição que cada card abre: a lista reaproveita as linhas, então a
 * ordem dos elementos na árvore não é a que a pessoa vê.
 */
const expectOrder = async (tab: typeof inHistory, words: string[]) => {
  for (const [position, word] of words.entries()) {
    expect(tab().getAllByRole('button', { name: word })).toHaveLength(1);
    await waitFor(async () => {
      jest.clearAllMocks();
      await fireEvent.press(tab().getByRole('button', { name: word }));
      expect(destination().params).toMatchObject({ word, index: String(position) });
    });
  }
};

beforeEach(() => {
  jest.clearAllMocks();
  mockFocus.clear();
  jest.spyOn(console, 'warn').mockImplementation(() => undefined);
  jest.spyOn(console, 'error').mockImplementation(() => undefined);
  alert = jest.spyOn(Alert, 'alert').mockImplementation(() => undefined);
  testDatabase = createTestDatabase();
  queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false, gcTime: Infinity },
      mutations: { gcTime: Infinity },
    },
  });
  registerDependencies();
  container.registerInstance(TOKENS.Database, testDatabase.database);
  container.registerInstance(TOKENS.DictionaryService, {
    lookup: async (word: string) =>
      word === 'missing'
        ? { status: 'not_found', word }
        : {
            status: 'found',
            detail: {
              word,
              phonetic: null,
              audioUrls: [],
              meanings: [{ partOfSpeech: 'noun', definitions: [{ definition: `About ${word}.` }] }],
            },
          },
  });
  container.registerInstance(TOKENS.SpeechService, { speak: jest.fn(), stop: jest.fn() });
});

afterEach(async () => {
  await cleanup();
  queryClient.clear();
  testDatabase.close();
  jest.restoreAllMocks();
});

describe('coração no detalhe', () => {
  it('salva e tira a palavra, e a aba Favorites acompanha', async () => {
    const app = await show('hello');
    const save = await inDetail().findByRole('button', { name: 'Save hello to favorites' });
    await waitFor(() => expect(save).toBeEnabled());
    expect(save).not.toBeSelected();

    await fireEvent.press(save);

    expect(
      await inDetail().findByRole('button', { name: 'Remove hello from favorites' }),
    ).toBeSelected();
    await waitFor(() => expect(saved('favorites')).toEqual([{ word: 'hello', user_id: null }]));
    await refocus();
    expect(await inFavorites().findByText('1 saved word')).toBeOnTheScreen();

    await app.open('today');
    await app.open('hello');
    await fireEvent.press(
      await inDetail().findByRole('button', { name: 'Remove hello from favorites' }),
    );

    expect(
      await inDetail().findByRole('button', { name: 'Save hello to favorites' }),
    ).toBeOnTheScreen();
    await waitFor(() => expect(saved('favorites')).toEqual([]));
    await refocus();
    expect(await inFavorites().findByText('Keep the words you love')).toBeOnTheScreen();
  });

  it('volta ao que era e avisa quando não consegue salvar', async () => {
    run(`CREATE TRIGGER falha BEFORE INSERT ON favorites BEGIN SELECT RAISE(ABORT, 'cheio'); END`);
    await show('hello');
    const save = await inDetail().findByRole('button', { name: 'Save hello to favorites' });
    await waitFor(() => expect(save).toBeEnabled());

    await fireEvent.press(save);

    await waitFor(() => expect(alertTitles()).toEqual(["Couldn't save the favorite"]));
    expect(
      await inDetail().findByRole('button', { name: 'Save hello to favorites' }),
    ).not.toBeSelected();
    expect(inFavorites().queryByRole('button', { name: 'hello' })).toBeNull();
  });

  it('não aparece quando a palavra não foi encontrada', async () => {
    await show('missing');

    expect(await inDetail().findByText('Word not found')).toBeOnTheScreen();
    expect(inDetail().queryByRole('button', { name: /favorites/ })).toBeNull();
    expect(saved('history')).toEqual([]);
  });
});

describe('aba Favorites', () => {
  it('mostra da mais recente para a mais antiga e abre a palavra pela posição', async () => {
    seed('favorites', ['alpha', 'bravo', 'charlie']);
    await show();

    expect(await inFavorites().findByText('3 saved words')).toBeOnTheScreen();
    expect(inFavorites().getByRole('header', { name: 'Favorites' })).toBeOnTheScreen();
    await expectOrder(inFavorites, ['charlie', 'bravo', 'alpha']);
    expect(destination().params).toMatchObject({ source: 'favorites' });
  });

  it('mostra só as palavras de quem usa sem conta', async () => {
    seed('favorites', ['alpha']);
    run(`INSERT INTO favorites (user_id, word, created_at) VALUES ('outra-pessoa', 'bravo', 9000)`);
    await show();

    expect(await inFavorites().findByText('1 saved word')).toBeOnTheScreen();
    expect(inFavorites().queryByRole('button', { name: 'bravo' })).toBeNull();
  });
});

describe('aba History', () => {
  it('leva para o topo a palavra vista de novo, sem repetir', async () => {
    const app = await show('hello');
    await inDetail().findByRole('header', { name: 'hello' });
    await app.open('today');
    expect(await inHistory().findByText('2 words viewed')).toBeOnTheScreen();
    await expectOrder(inHistory, ['today', 'hello']);

    await app.open('hello');

    await expectOrder(inHistory, ['hello', 'today']);
    expect(inHistory().getByText('2 words viewed')).toBeOnTheScreen();
    expect(inHistory().getByRole('header', { name: 'History' })).toBeOnTheScreen();
    expect(destination().params).toMatchObject({ source: 'history' });
  });

  it('só apaga depois de confirmar, e não mexe nos favoritos', async () => {
    seed('history', ['alpha', 'bravo']);
    seed('favorites', ['alpha']);
    run(`INSERT INTO history (user_id, word, viewed_at) VALUES ('outra-pessoa', 'delta', 9000)`);
    await show();
    await fireEvent.press(await inHistory().findByRole('button', { name: 'Clear' }));
    expect(alertTitles()).toEqual(['Clear history?']);
    await pressAlert('Cancel');
    expect(saved('history')).toHaveLength(3);

    await fireEvent.press(inHistory().getByRole('button', { name: 'Clear' }));
    await pressAlert('Clear');

    expect(
      await inHistory().findByRole('header', { name: 'A fresh page awaits' }),
    ).toBeOnTheScreen();
    expect(saved('history')).toEqual([{ word: 'delta', user_id: 'outra-pessoa' }]);
    expect(saved('favorites')).toEqual([{ word: 'alpha', user_id: null }]);
    expect(inFavorites().getByText('1 saved word')).toBeOnTheScreen();
  });

  it('mantém as palavras e avisa quando não consegue apagar', async () => {
    seed('history', ['alpha']);
    run(`CREATE TRIGGER falha BEFORE DELETE ON history BEGIN SELECT RAISE(ABORT, 'preso'); END`);
    await show();
    await fireEvent.press(await inHistory().findByRole('button', { name: 'Clear' }));
    await pressAlert('Clear');

    await waitFor(() => expect(alertTitles().at(-1)).toBe("Couldn't clear the history"));
    expect(await inHistory().findByRole('button', { name: 'alpha' })).toBeOnTheScreen();
    expect(inHistory().getByText('1 word viewed')).toBeOnTheScreen();
  });
});

describe.each([
  {
    tab: 'historico',
    table: 'history',
    empty: 'A fresh page awaits',
    error: "Couldn't load your history",
  },
  {
    tab: 'favoritos',
    table: 'favorites',
    empty: 'Keep the words you love',
    error: "Couldn't load your favorites",
  },
] as const)('estados da aba $tab', ({ tab, table, empty, error }) => {
  it('vazia, leva para a lista de palavras', async () => {
    await show();
    const area = within(screen.getByTestId(tab));

    expect(await area.findByRole('header', { name: empty })).toBeOnTheScreen();
    await fireEvent.press(area.getByRole('button', { name: 'Explore word list' }));

    expect(['/', '/(tabs)', '/(tabs)/', '/(tabs)/index', 'index']).toContain(destination().path);
  });

  it('mostra a falha ao ler e tenta de novo', async () => {
    seed(table, ['alpha']);
    run(`ALTER TABLE ${table} RENAME TO fora`);
    await show();
    const area = () => within(screen.getByTestId(tab));
    expect(await area().findByText(error)).toBeOnTheScreen();

    run(`ALTER TABLE fora RENAME TO ${table}`);
    await fireEvent.press(area().getByRole('button', { name: 'Try again' }));

    expect(await area().findByRole('button', { name: 'alpha' })).toBeOnTheScreen();
    expect(area().queryByText(error)).toBeNull();
  });
});
