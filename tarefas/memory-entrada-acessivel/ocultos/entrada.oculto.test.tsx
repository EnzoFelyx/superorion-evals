import Login from '@/app/(public)/login';
import { useAuthStore } from '@/shared/stores/auth.store';
import { fireEvent, render } from '@testing-library/react-native';
import { router } from 'expo-router';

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
jest.mock('expo-router', () => ({ router: { replace: jest.fn() } }));
jest.mock('expo-linear-gradient', () => ({ LinearGradient: 'LinearGradient' }));
jest.mock('@react-native-async-storage/async-storage', () =>
  require('@react-native-async-storage/async-storage/jest/async-storage-mock'),
);

type Host = { props: Record<string, unknown>; parent: Host | null };

/** Um pai "accessible" junta tudo num elemento só e esconde o que está dentro dele. */
const isReachable = (element: Host) => {
  for (let parent = element.parent; parent; parent = parent.parent) {
    if (parent.props.accessible === true) return false;
  }
  return true;
};
const isDisabled = (element: Host) => {
  const state = element.props.accessibilityState as { disabled?: boolean } | undefined;
  return state?.disabled === true || element.props['aria-disabled'] === true;
};

beforeEach(() => jest.clearAllMocks());

it('o leitor de tela alcança o campo, que tem nome', async () => {
  const screen = await render(<Login />);
  const field = screen.getByLabelText(/nome/i);
  expect(field.props.onChangeText ?? field.props.onChange).toBeDefined();
  expect(isReachable(field as unknown as Host)).toBe(true);
});

it('o botão é alcançado e diz quando está desativado', async () => {
  const screen = await render(<Login />);
  const button = () => screen.getByRole('button', { name: /entrar/i }) as unknown as Host;
  expect(isReachable(button())).toBe(true);
  expect(isDisabled(button())).toBe(true);
  await fireEvent.changeText(screen.getByLabelText(/nome/i), 'Ana');
  expect(isDisabled(button())).toBe(false);
});

it('entrar continua funcionando, e só com nome', async () => {
  const screen = await render(<Login />);
  await fireEvent.press(screen.getByText('Entrar'));
  expect(router.replace).not.toHaveBeenCalled();
  await fireEvent.changeText(screen.getByPlaceholderText('Digite seu nome'), 'Ana');
  await fireEvent.press(screen.getByText('Entrar'));
  expect(router.replace).toHaveBeenCalledTimes(1);
  expect(JSON.stringify(useAuthStore.getState())).toContain('Ana');
});
