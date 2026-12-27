import {
  act,
  cleanup,
  fireEvent,
  render,
  renderHook,
  screen,
  waitFor,
} from '@testing-library/react-native';
import * as Notifications from 'expo-notifications';
import { router } from 'expo-router';
import { sql } from 'drizzle-orm';

import NewCardRoute from '@/app/card/new';
import { DEFAULT_REMINDER_MINUTES } from '@/constants/limits';
import { db } from '@/db/client';
import { useBoardViewModel } from '@/features/board/viewmodel/useBoardViewModel';
import { snackbarStore } from '@/features/feedback/model/snackbarStore';
import { historyStore } from '@/features/history/model/historyStore';
import { ptBR } from '@/i18n/pt-BR';
import { emitDataChange } from '@/test/dataChanges';
import { createTestRepositories, seedBoard, seedCards, titlesIn } from '@/test/testRepositories';

// Os testes usam a rota e o quadro de verdade, sobre o banco em memória. Só a navegação e o que é
// nativo são falsos.
const mockParams: { columnId?: string } = {};
const mockRedirect = jest.fn();
jest.mock('expo-router', () => {
  const mockRouter = {
    back: jest.fn(),
    push: jest.fn(),
    navigate: jest.fn(),
    replace: jest.fn(),
    dismiss: jest.fn(),
    canGoBack: () => true,
  };
  return {
    router: mockRouter,
    useRouter: () => mockRouter,
    useNavigation: () => ({ setOptions: jest.fn(), goBack: mockRouter.back }),
    useLocalSearchParams: () => mockParams,
    useFocusEffect: jest.fn(),
    useIsFocused: () => true,
    usePreventRemove: jest.fn(),
    Redirect: ({ href }: { href: string }) => {
      mockRedirect(href);
      return null;
    },
  };
});
jest.mock('@/hooks/useSheetFitDetent', () => ({ useSheetFitDetent: jest.fn() }));
// O seletor nativo guarda o que recebeu, para o teste trocar a data como a pessoa faria.
const mockPicker = jest.fn();
jest.mock('@expo/ui/swift-ui', () => {
  const plain = ({ children }: { children?: unknown }) => children ?? null;
  return new Proxy(
    {
      __esModule: true,
      DatePicker: (props: object) => {
        mockPicker(props);
        return null;
      },
    } as Record<string, unknown>,
    { get: (target, name) => (name in target ? target[name as string] : plain) },
  );
});
jest.mock(
  '@expo/ui/swift-ui/modifiers',
  () => new Proxy({ __esModule: true }, { get: () => () => ({}) }),
);

interface PickerProps {
  selection?: Date;
  onDateChange?: (date: Date) => void;
}

const LOCK_MS = 2000;
const repositories = createTestRepositories(db);
let clock = Date.now();

const permission = (status: 'granted' | 'denied' | 'undetermined') =>
  jest
    .mocked(Notifications.getPermissionsAsync)
    .mockResolvedValue({ status, granted: status === 'granted' } as never);

const settle = () => act(() => new Promise<void>((resolve) => setTimeout(resolve, 30)));

async function openSheet(columnId: string) {
  mockParams.columnId = columnId;
  const view = await render(<NewCardRoute />);
  await settle();
  return view;
}
const typeTitle = (title: string) =>
  fireEvent.changeText(screen.getByLabelText('Título do cartão'), title);
const createButton = () => screen.getByRole('button', { name: 'Criar cartão' });
const dueSwitch = () => screen.getByRole('switch', { name: /Data e horário/ });
const create = async () => {
  await fireEvent.press(createButton());
  await settle();
  await act(async () => emitDataChange());
  await settle();
};
const cardsOf = (columnId: string) => repositories.cards.listByColumn(columnId);

/** Para onde a tela mandou abrir, venha o destino por objeto ou por endereço. */
const opened = () =>
  [...jest.mocked(router.push).mock.calls, ...jest.mocked(router.navigate).mock.calls].map(
    ([href]) => (typeof href === 'string' ? href : `${href.pathname}?${JSON.stringify(href.params)}`),
  );

const tomorrowAt9 = () => {
  const date = new Date();
  date.setDate(date.getDate() + 1);
  date.setHours(9, 0, 0, 0);
  return date;
};

beforeEach(() => {
  jest.clearAllMocks();
  jest.spyOn(console, 'warn').mockImplementation(() => undefined);
  // A trava de navegação do app vale por um instante entre um teste e outro.
  const realNow = Date.now.bind(Date);
  const start = realNow();
  clock += LOCK_MS;
  const offset = clock - start;
  jest.spyOn(Date, 'now').mockImplementation(() => realNow() + Math.max(offset, 0));
  permission('granted');
});

afterEach(async () => {
  await cleanup();
  jest.restoreAllMocks();
});

test('o botão só liga com um título de verdade', async () => {
  const { todo } = await seedBoard(repositories);
  await openSheet(todo.id);

  expect(createButton()).toBeDisabled();
  await typeTitle('   ');
  expect(createButton()).toBeDisabled();
  await typeTitle('Estudar');
  expect(createButton()).toBeEnabled();
});

test('cria no fim da coluna, sem prazo, e fecha sem abrir o detalhe', async () => {
  const { todo } = await seedBoard(repositories);
  await seedCards(repositories, todo.id, ['Primeiro', 'Segundo']);
  await openSheet(todo.id);

  await typeTitle('  Estudar  ');
  await create();

  expect(await titlesIn(repositories, todo.id)).toEqual(['Primeiro', 'Segundo', 'Estudar']);
  expect((await cardsOf(todo.id)).at(-1)).toMatchObject({ dueAt: null, reminderMinutes: null });
  expect(router.back).toHaveBeenCalledTimes(1);
  expect(opened()).toEqual([]);
});

test('o prazo começa amanhã às 9h, com o lembrete padrão', async () => {
  const { todo } = await seedBoard(repositories);
  await openSheet(todo.id);
  expect(dueSwitch()).not.toBeChecked();
  expect(mockPicker).not.toHaveBeenCalled();

  await typeTitle('Dentista');
  await fireEvent.press(dueSwitch());
  expect(dueSwitch()).toBeChecked();
  expect(mockPicker).toHaveBeenCalled();
  await create();

  expect(await cardsOf(todo.id)).toEqual([
    expect.objectContaining({
      dueAt: tomorrowAt9().toISOString(),
      reminderMinutes: DEFAULT_REMINDER_MINUTES,
    }),
  ]);
  expect(opened()).toEqual([]);
});

test('grava o dia e o horário escolhidos no seletor', async () => {
  const { todo } = await seedBoard(repositories);
  await openSheet(todo.id);
  await typeTitle('Dentista');
  await fireEvent.press(dueSwitch());
  const chosen = tomorrowAt9();
  chosen.setHours(16, 30);

  await act(async () => (mockPicker.mock.lastCall?.[0] as PickerProps).onDateChange?.(chosen));
  await create();

  expect((await cardsOf(todo.id))[0]?.dueAt).toBe(chosen.toISOString());
});

test('desligar a data tira o prazo e o lembrete', async () => {
  const { todo } = await seedBoard(repositories);
  await openSheet(todo.id);
  await typeTitle('Dentista');
  await fireEvent.press(dueSwitch());
  await fireEvent.press(dueSwitch());

  await create();

  expect((await cardsOf(todo.id))[0]).toMatchObject({ dueAt: null, reminderMinutes: null });
});

test('entra no histórico, e desfazer apaga o cartão', async () => {
  const { todo } = await seedBoard(repositories);
  await openSheet(todo.id);
  await typeTitle('Estudar');
  await create();
  expect(historyStore.nextUndoName()).toBe('Criação');

  await historyStore.undoLast();

  expect(await titlesIn(repositories, todo.id)).toEqual([]);
});

test('se gravar falhar, a folha continua aberta, com o título e o erro', async () => {
  const { todo } = await seedBoard(repositories);
  await openSheet(todo.id);
  await typeTitle('Estudar');
  db.run(sql`CREATE TRIGGER falha BEFORE INSERT ON cards BEGIN SELECT RAISE(ABORT, 'cheio'); END`);

  try {
    await create();
  } finally {
    db.run(sql`DROP TRIGGER falha`);
  }

  expect(screen.getByText(ptBR.common.saveError)).toBeOnTheScreen();
  expect(screen.getByLabelText('Título do cartão').props.value).toBe('Estudar');
  expect(router.back).not.toHaveBeenCalled();
  expect(historyStore.nextUndoName()).toBeNull();
});

test.each([
  ['undetermined', true, true],
  ['undetermined', false, false],
  ['denied', true, false],
] as const)(
  'permissão %s, com lembrete %s: explica as notificações = %s',
  async (status, hasReminder, explains) => {
    permission(status);
    const { todo } = await seedBoard(repositories);
    await openSheet(todo.id);
    await typeTitle('Dentista');
    if (hasReminder) await fireEvent.press(dueSwitch());

    await create();

    expect(await titlesIn(repositories, todo.id)).toEqual(['Dentista']);
    await waitFor(() =>
      expect(opened().some((href) => href.startsWith('/permissions/notifications'))).toBe(explains),
    );
  },
);

test('columnId inválido volta para a tela inicial', async () => {
  await openSheet('nao-e-um-uuid');

  expect(
    [...mockRedirect.mock.calls, ...jest.mocked(router.replace).mock.calls].map(([href]) => href),
  ).toContain('/');
  expect(screen.queryByRole('button', { name: 'Criar cartão' })).toBeNull();
});

describe('no quadro', () => {
  async function openBoard() {
    const { board, todo } = await seedBoard(repositories);
    await seedCards(repositories, todo.id, ['Estudar']);
    const { result } = await renderHook(() => useBoardViewModel(board.id));
    await waitFor(() => expect(result.current.columns).toHaveLength(2));
    return { result, todo };
  }

  test('"Adicionar cartão" abre a folha da coluna, sem criar nada', async () => {
    const { result, todo } = await openBoard();

    await act(async () => void result.current.addCard(todo.id));
    await settle();

    expect(opened()).toHaveLength(1);
    expect(opened()[0]).toMatch(/^\/card\/new\?/);
    expect(opened()[0]).toContain(todo.id);
    expect(await titlesIn(repositories, todo.id)).toEqual(['Estudar']);
  });

  test('avisa só quando a busca esconde o cartão novo', async () => {
    const { result, todo } = await openBoard();
    await act(async () => result.current.search.start());
    await act(async () => result.current.search.setQuery('estudar'));
    const first = await openSheet(todo.id);

    await typeTitle('Estudar inglês');
    await create();
    expect(snackbarStore.getSnapshot()?.message).not.toBe(ptBR.board.filter.newCardHidden);
    // No app a folha fecha depois de criar: o cartão seguinte sai de uma folha nova. Uma solução
    // pode travar o botão depois do primeiro toque, para não criar o cartão duas vezes.
    await first.unmount();
    await openSheet(todo.id);

    await typeTitle('Dentista');
    await create();
    await waitFor(() =>
      expect(snackbarStore.getSnapshot()?.message).toBe(ptBR.board.filter.newCardHidden),
    );
  });
});
