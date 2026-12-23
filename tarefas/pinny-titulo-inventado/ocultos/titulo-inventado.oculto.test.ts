import { type AiEngine, createAiInterpreter } from '@/features/voice/model/aiInterpreter';
import type { DraftContext } from '@/features/voice/model/cardDraft';

// Só pela entrada pública (o interpretador com uma IA falsa): não depende de onde a regra foi escrita.
const context: DraftContext = {
  now: new Date(2026, 11, 12, 10, 0),
  columnId: 'todo',
  columns: [
    { id: 'todo', title: 'Pendentes' },
    { id: 'doing', title: 'Em andamento' },
  ],
};

function interpret(spoken: string, suggestion: { title: string; details?: string; [key: string]: unknown }) {
  const engine: AiEngine = {
    isAvailable: async () => true,
    suggest: async () => ({ details: '', dueDate: '', dueTime: '', priority: 'none', column: '', ...suggestion }),
  };
  return createAiInterpreter(engine).interpret(spoken, context);
}

test('título com palavra inventada dá lugar ao que foi dito', async () => {
  expect((await interpret('Picolé', { title: 'Comprar picolé' })).title).toBe('Picolé');
});

test('uma palavra dentro de outra não conta como dita', async () => {
  expect((await interpret('comprar salgado', { title: 'Comprar sal' })).title).toBe('Comprar salgado');
});

test('título só com palavras ditas continua o da IA, sem ligar para acento e maiúscula', async () => {
  const draft = await interpret('eu tava pensando em revisar a apresentação do cliente', {
    title: 'Revisar apresentacao do CLIENTE',
  });
  expect(draft.title).toBe('Revisar apresentacao do CLIENTE');
});

test('descrição com palavra inventada some, e a que foi dita fica', async () => {
  const invented = await interpret('ligar para a Ana', { title: 'Ligar para a Ana', details: 'Lembrar do aniversário dela' });
  expect(invented.title).toBe('Ligar para a Ana');
  expect(invented.description).toBe('');

  const said = await interpret('mandar a proposta com o orçamento revisado', {
    title: 'Mandar a proposta',
    details: 'com o orçamento revisado',
  });
  expect(said.description).toBe('Com o orçamento revisado');
});

test('trocar o título não joga fora o resto que a IA entendeu', async () => {
  const draft = await interpret('picolé no fim do mês, coluna em andamento', {
    title: 'Comprar picolé',
    dueDate: '2026-12-31',
    priority: 'high',
    column: 'Em andamento',
  });
  expect(draft.title).not.toMatch(/comprar/i);
  expect(draft.title).toMatch(/^Picolé/);
  expect(draft.priority).toBe('high');
  expect(draft.columnId).toBe('doing');
  expect(new Date(draft.dueAt ?? '').getDate()).toBe(31);
});
