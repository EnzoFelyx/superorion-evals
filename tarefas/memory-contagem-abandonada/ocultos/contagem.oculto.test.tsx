import { useGameStore } from '@/shared/stores/game.store';
import { useGameViewModel } from '@/screens/game/useGame.viewModel';
import { act } from 'react';
import { createRoot } from 'test-renderer';

// Fronteiras da tela: a navegação e a parte nativa das animações. O resto (store e tempos) é o código de verdade.
jest.mock('react-native-reanimated', () => {
  const curve = () => (time: number) => time;
  return { Easing: new Proxy({}, { get: () => curve }) };
});
jest.mock('expo-router', () => {
  const navigation = { setOptions: jest.fn() };
  return {
    router: { replace: jest.fn() },
    useLocalSearchParams: () => ({ themeId: mockThemeId, difficulty: 'Fácil' }),
    useNavigation: () => navigation,
  };
});
jest.mock('expo-router/react-navigation', () => ({ usePreventRemove: jest.fn() }));
jest.mock('@react-native-async-storage/async-storage', () =>
  require('@react-native-async-storage/async-storage/jest/async-storage-mock'),
);

// O nome começa com "mock" porque o Jest só deixa o jest.mock ler variáveis assim.
let mockThemeId = '';

type Game = ReturnType<typeof useGameViewModel>;

/** Tempo de sobra para qualquer sequência de começo terminar. */
const LONG_WAIT_MS = 20_000;
const { challengeTheme } = jest.requireActual('@/shared/utils/challenger');

async function openGame() {
  const current: { game?: Game } = {};
  const Screen = () => {
    current.game = useGameViewModel();
    return null;
  };
  const root = createRoot();
  await act(async () => root.render(<Screen />));
  return {
    countdownEnds: () => act(async () => current.game?.handleCountdown()),
    leave: () => act(async () => root.unmount()),
  };
}
const wait = (ms: number) => act(async () => jest.advanceTimersByTime(ms));

/** Quanto tempo a partida leva para começar depois da contagem. */
async function timeToStart(): Promise<number> {
  const STEP_MS = 50;
  for (let elapsed = 0; elapsed <= LONG_WAIT_MS; elapsed += STEP_MS) {
    if (useGameStore.getState().status === 'playing') return elapsed;
    await wait(STEP_MS);
  }
  throw new Error('a partida não começou');
}

describe('contagem abandonada', () => {
  beforeEach(() => {
    jest.useFakeTimers();
    // A animação de entrada é sorteada: fixa, para os tempos serem comparáveis.
    jest.spyOn(Math, 'random').mockReturnValue(0);
    mockThemeId = challengeTheme[0].id;
  });

  afterEach(() => {
    useGameStore.getState().clearGame();
    jest.useRealTimers();
    jest.restoreAllMocks();
  });

  it('a partida começa depois da contagem', async () => {
    const screen = await openGame();
    await screen.countdownEnds();
    expect(await timeToStart()).toBeGreaterThan(0);
    await screen.leave();
  });

  it('sair durante o começo não inicia nenhuma partida', async () => {
    const screen = await openGame();
    await screen.countdownEnds();
    await screen.leave();
    await wait(LONG_WAIT_MS);
    expect(useGameStore.getState().status).toBe('idle');
  });

  it('a partida seguinte não começa antes da hora', async () => {
    const first = await openGame();
    await first.countdownEnds();
    const normal = await timeToStart();
    await first.leave();

    const abandoned = await openGame();
    await abandoned.countdownEnds();
    await wait(normal / 2);
    await abandoned.leave();

    const next = await openGame();
    await next.countdownEnds();
    expect(await timeToStart()).toBe(normal);
    await next.leave();
  });
});
