import { DiffSelections } from '@/screens/home/components/DiffSelection';
import { diffConfigs } from '@/shared/utils/challenger';
import { render } from '@testing-library/react-native';

// A parte nativa das animações não existe no teste: os componentes ficam parados, e o resto é o código de verdade.
jest.mock('react-native-reanimated', () => {
  const ReactNative = jest.requireActual('react-native');
  const { useRef } = jest.requireActual('react');
  const curve = () => (time: number) => time;
  const target = (value: unknown) => value;
  const known: Record<string, unknown> = {
    __esModule: true,
    default: {
      View: ReactNative.View,
      Text: ReactNative.Text,
      Image: ReactNative.Image,
      createAnimatedComponent: (component: unknown) => component,
    },
    Easing: new Proxy({}, { get: () => curve }),
    useSharedValue: (initial: unknown) => useRef({ value: initial, get: () => initial, set: () => undefined }).current,
    useAnimatedStyle: () => ({}),
    withTiming: target,
    withSpring: target,
    withDelay: (_delay: number, value: unknown) => value,
    withRepeat: target,
    withSequence: (...values: unknown[]) => values.at(-1),
  };
  return new Proxy(known, { get: (mock, name) => mock[String(name)] ?? jest.fn() });
});
jest.mock('@expo/vector-icons', () => ({ MaterialCommunityIcons: () => null }));

const MATCH_SECONDS = { Fácil: 60, Médio: 30, Difícil: 15 } as const;
const cases = Object.entries(MATCH_SECONDS) as [keyof typeof MATCH_SECONDS, number][];

it.each(cases)('%s mostra a duração real da partida', async (difficulty, seconds) => {
  const screen = await render(
    <DiffSelections selectedDiff={difficulty} setSelectedDiff={jest.fn()} />,
  );
  expect(screen.getByText(new RegExp(`^${seconds}\\s*(s|seg|sec|segundos)\\.?$`, 'i'))).toBeTruthy();
});

it.each(cases)('%s continua com a mesma duração', (difficulty, seconds) => {
  expect(diffConfigs[difficulty].timeLimit).toBe(seconds);
});
