import { AppState, type AppStateStatus } from 'react-native';

type Listener = (state: AppStateStatus) => void;

// O app em primeiro ou segundo plano, controlado pelo teste.
const listeners = new Set<Listener>();
let current: AppStateStatus = 'active';

Object.defineProperty(AppState, 'currentState', { get: () => current, configurable: true });
AppState.addEventListener = ((type: string, listener: Listener) => {
  if (type === 'change') listeners.add(listener);
  return { remove: () => void listeners.delete(listener) };
}) as typeof AppState.addEventListener;

export function setAppState(state: AppStateStatus): void {
  current = state;
  [...listeners].forEach((listener) => listener(state));
}
