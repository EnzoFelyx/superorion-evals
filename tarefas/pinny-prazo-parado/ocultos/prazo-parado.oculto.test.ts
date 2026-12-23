import { act, renderHook, waitFor } from '@testing-library/react-native';

// Vem antes do app, para valer também para um relógio criado fora das telas.
import { setAppState } from './prazo-parado.oculto.appState';

import { db } from '@/db/client';
import { createBoardRepository } from '@/features/board/model/boardRepository';
import { createColumnRepository } from '@/features/board/model/columnRepository';
import { useBoardData } from '@/features/board/viewmodel/useBoardData';
import { createCardRepository } from '@/features/card/model/cardRepository';
import { useCardDetailViewModel } from '@/features/card/viewmodel/useCardDetailViewModel';
import { createFolderRepository } from '@/features/folders/model/folderRepository';

// Os testes olham só o que a tela recebe. O foco roda de verdade (como efeito), para aceitar
// também a solução que só conta o tempo com a tela em foco.
jest.mock('expo-router', () => {
  const { useEffect } = jest.requireActual<typeof import('react')>('react');
  return {
    router: { back: jest.fn(), push: jest.fn(), replace: jest.fn(), canGoBack: () => true },
    useRouter: () => ({ back: jest.fn(), push: jest.fn(), replace: jest.fn() }),
    useFocusEffect: (effect: () => void | (() => void)) => useEffect(effect, [effect]),
    useIsFocused: () => true,
    usePreventRemove: jest.fn(),
  };
});
jest.mock('@/navigation/openRoute', () => ({ openRoute: jest.fn() }));
jest.mock('@/db/changes', () => ({ subscribeToDataChanges: () => () => undefined }));
jest.mock('expo-sensors', () => ({
  Accelerometer: {
    isAvailableAsync: async () => false,
    setUpdateInterval: jest.fn(),
    addListener: () => ({ remove: jest.fn() }),
  },
}));
jest.mock('@/modules/shake-to-undo', () => ({ isShakeToUndoEnabledAsync: async () => false }));
jest.mock('expo-image-picker', () => ({}));
jest.mock('expo-image-manipulator', () => ({ ImageManipulator: {}, SaveFormat: { JPEG: 'jpeg' } }));

const MINUTE = 60_000;
const START = new Date(2026, 4, 18, 9, 0);
// Vence 10 minutos depois de a tela abrir.
const DUE = new Date(START.getTime() + 10 * MINUTE);

const folders = createFolderRepository(db);
const boards = createBoardRepository(db);
const columns = createColumnRepository(db);
const cards = createCardRepository(db);

beforeEach(() => {
  jest.useFakeTimers({ now: START, doNotFake: ['nextTick', 'setImmediate', 'queueMicrotask'] });
});

afterEach(() => {
  jest.useRealTimers();
});

async function seed(dueAt: Date) {
  const folder = await folders.create({ title: 'Pessoal' });
  const board = await boards.create(folder.id, 'Semana');
  const todo = await columns.create(board.id, 'Pendentes');
  const other = await columns.create(board.id, 'Ideias');
  const card = await cards.create({ columnId: todo.id, title: 'Prova' });
  await cards.update(card.id, { dueAt: dueAt.toISOString() });
  await cards.create({ columnId: other.id, title: 'Sem prazo' });
  return { boardId: board.id, cardId: card.id };
}

async function openBoard(dueAt = DUE) {
  const { boardId } = await seed(dueAt);
  const { result } = await renderHook(() => useBoardData(boardId));
  await waitFor(() => expect(result.current.columns).toHaveLength(2));
  return { result, deadline: () => result.current.columns[0]?.cards[0]?.deadline };
}

async function openCard() {
  const { cardId } = await seed(DUE);
  const { result } = await renderHook(() => useCardDetailViewModel(cardId));
  await waitFor(() => expect(result.current.isLoading).toBe(false));
  return result;
}

const wait = (ms: number) => act(async () => jest.advanceTimersByTime(ms));

/** Em segundo plano o iOS para os timers: o relógio anda, e eles não. */
async function comeBackAfter(ms: number) {
  await act(async () => setAppState('background'));
  jest.setSystemTime(Date.now() + ms);
  await act(async () => setAppState('active'));
  // Folga de um segundo para quem agenda a atualização, bem menos que o minuto do relógio.
  await wait(1000);
}

test('quadro aberto: o cartão que vence vira atrasado em até um minuto', async () => {
  const { deadline } = await openBoard();
  expect(deadline()?.status).toBe('soon');
  await wait(9 * MINUTE);
  expect(deadline()?.status).toBe('soon');
  await wait(2 * MINUTE + 1000);
  expect(deadline()?.status).toBe('overdue');
});

test('quadro: a coluna em que nada mudou não é redesenhada', async () => {
  const { result, deadline } = await openBoard();
  const [, untouched] = result.current.columns;
  await wait(12 * MINUTE);
  expect(deadline()?.status).toBe('overdue');
  expect(result.current.columns[1]).toBe(untouched);
});

test('quadro: atualiza na volta do segundo plano', async () => {
  const { deadline } = await openBoard();
  await comeBackAfter(30 * MINUTE);
  expect(deadline()?.status).toBe('overdue');
});

test('cartão aberto: vira atrasado em até um minuto', async () => {
  const result = await openCard();
  expect(result.current.dueDate?.status).toBe('soon');
  await wait(11 * MINUTE + 1000);
  expect(result.current.dueDate?.status).toBe('overdue');
});

test('cartão aberto: atualiza na volta do segundo plano', async () => {
  const result = await openCard();
  await comeBackAfter(30 * MINUTE);
  expect(result.current.dueDate?.status).toBe('overdue');
});

test('prazo de outro ano mostra o ano, e o deste ano continua sem', async () => {
  const nextYear = await openBoard(new Date(2027, 4, 20, 9, 0));
  expect(nextYear.deadline()?.text).toBe('20 mai 2027');
  const sameYear = await openBoard(new Date(2026, 6, 20, 9, 0));
  expect(sameYear.deadline()?.text).toBe('20 jul');
});
