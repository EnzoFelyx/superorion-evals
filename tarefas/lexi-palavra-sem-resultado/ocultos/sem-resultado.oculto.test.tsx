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
import { StyleSheet, View } from 'react-native';

import WordListRoute from '@/app/(tabs)/index';
import WordRoute from '@/app/word/[word]';
import { NOT_FOUND_CACHE_TTL_MS } from '@/constants/words';
import { createTestDatabase, type TestDatabase } from '@/core/database/testing/createTestDatabase';
import { container } from '@/core/di/container';
import { registerDependencies } from '@/core/di/registerDependencies';
import { TOKENS } from '@/core/di/tokens';
import { ptBR } from '@/i18n/pt-BR';

// O app usa o banco em memória, com as migrations de verdade; só a navegação e a API são falsas.
jest.mock('@/core/database/client', () => ({ database: {}, sqliteConnection: {} }));
jest.mock('expo-audio', () => ({ createAudioPlayer: jest.fn(), setAudioModeAsync: jest.fn() }));
jest.mock('expo-speech', () => ({ speak: jest.fn(), stop: jest.fn() }));

const mockRouter = {
  push: jest.fn(),
  navigate: jest.fn(),
  replace: jest.fn(),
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

const HINT = 'No result the last time. Opens the word to try again';
const NORMAL_HINT = 'Opens the meanings and pronunciation';

let testDatabase: TestDatabase;
let queryClient: QueryClient;
/** O que a API falsa responde: as palavras daqui não existem. */
let missing: Set<string>;

const cache = (word: string, status: 'ok' | 'not_found', age = 0) =>
  testDatabase.sqlite
    .prepare('INSERT INTO word_cache (word, payload, status, fetched_at) VALUES (?, ?, ?, ?)')
    .run(
      word,
      status === 'ok' ? JSON.stringify({ word, phonetic: null, audioUrls: [], meanings: [] }) : null,
      status,
      Date.now() - age,
    );

/** A lista fica montada atrás do detalhe, como no app. */
const App = ({ word }: { word?: string }) => {
  if (word) mockWord = word;
  return (
    <QueryClientProvider client={queryClient}>
      <View testID="lista">
        <WordListRoute />
      </View>
      <View testID="detalhe">{word ? <WordRoute key={word} /> : null}</View>
    </QueryClientProvider>
  );
};

const refocus = () => act(async () => mockFocus.forEach((effect) => effect()));
const settle = () => act(() => new Promise<void>((resolve) => setTimeout(resolve, 50)));
const card = (word: string) =>
  within(screen.getByTestId('lista')).getByRole('button', { name: word });
const hint = (word: string) => card(word).props.accessibilityHint as string;
/** A aparência do card inteiro, sem depender de como a solução escolheu apagar. */
const look = (word: string) => {
  const target = card(word);
  const text = within(target).getByText(word);
  return [target, text].map(({ props }) =>
    JSON.stringify([props.className, StyleSheet.flatten(props.style)]),
  );
};
const show = async (word?: string) => {
  const view = await render(<App word={word} />);
  await waitFor(() => expect(card('hello')).toBeOnTheScreen());
  await settle();
  return view;
};

beforeEach(() => {
  jest.clearAllMocks();
  mockFocus.clear();
  jest.spyOn(console, 'warn').mockImplementation(() => undefined);
  jest.spyOn(console, 'error').mockImplementation(() => undefined);
  testDatabase = createTestDatabase();
  ['hello', 'today', 'zzz'].forEach((word, position) =>
    testDatabase.sqlite
      .prepare('INSERT INTO words (word, sort_key) VALUES (?, ?)')
      .run(word, position + 1),
  );
  missing = new Set();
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
      missing.has(word)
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

it('apaga só o card da palavra sem resultado, que continua abrindo', async () => {
  cache('zzz', 'not_found');
  cache('today', 'ok');
  await show();

  await waitFor(() => expect(hint('zzz')).toBe(HINT));
  expect(hint('today')).toBe(NORMAL_HINT);
  expect(hint('hello')).toBe(NORMAL_HINT);
  const [dimmedCard, dimmedText] = look('zzz');
  const [normalCard, normalText] = look('hello');
  expect(`${dimmedCard}${dimmedText}`).not.toBe(`${normalCard}${normalText}`);

  await fireEvent.press(card('zzz'));
  expect(
    [...mockRouter.push.mock.calls, ...mockRouter.navigate.mock.calls].map((call) =>
      JSON.stringify(call),
    ),
  ).toEqual([expect.stringContaining('zzz')]);
});

it('mostra normal a palavra com o prazo vencido', async () => {
  cache('zzz', 'not_found', NOT_FOUND_CACHE_TTL_MS + 60_000);
  cache('today', 'not_found', NOT_FOUND_CACHE_TTL_MS - 60_000);
  await show();

  await waitFor(() => expect(hint('today')).toBe(HINT));
  expect(hint('zzz')).toBe(NORMAL_HINT);
});

it('apaga o card quando o detalhe termina sem resultado', async () => {
  missing.add('zzz');
  const view = await show();
  expect(hint('zzz')).toBe(NORMAL_HINT);

  await view.rerender(<App word="zzz" />);
  await within(screen.getByTestId('detalhe')).findByText('Word not found');
  await settle();
  await refocus();

  await waitFor(() => expect(hint('zzz')).toBe(HINT));
  expect(hint('hello')).toBe(NORMAL_HINT);
});

it('volta ao normal quando a nova tentativa encontra a palavra', async () => {
  cache('zzz', 'not_found');
  await show('zzz');
  const detail = within(screen.getByTestId('detalhe'));
  await detail.findByText('Word not found');
  await waitFor(() => expect(hint('zzz')).toBe(HINT));

  await fireEvent.press(detail.getByRole('button', { name: /retry|try again/i }));
  await detail.findByText(/About zzz/);
  await settle();
  await refocus();

  await waitFor(() => expect(hint('zzz')).toBe(NORMAL_HINT));
});

it('mostra a lista normal quando não consegue ler o cache', async () => {
  testDatabase.sqlite.exec('ALTER TABLE word_cache RENAME TO fora');
  await show();

  expect(hint('hello')).toBe(NORMAL_HINT);
  expect(hint('zzz')).toBe(NORMAL_HINT);
});

it('tem a dica em português', () => {
  expect(JSON.stringify(ptBR)).toContain(
    'Sem resultado na última busca. Abre a palavra para tentar de novo',
  );
});
