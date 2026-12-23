import { getProducts, getProductsCategories } from "@/shared/services/product.service"
import { useFilterStore } from "@/shared/store/use-filter-store"
import { Filter } from "@/viewModels/Home/components/Filter"
import { useHomeViewModel } from "@/viewModels/Home/useHome.viewModel"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { fireEvent, render, screen, waitFor } from "@testing-library/react-native"

// Fronteiras simuladas: a API e a parte nativa das animações. O teste digita na tela, sem olhar como o código
// foi organizado.
jest.mock("react-native-worklets", () => require("react-native-worklets/src/mock"))
jest.mock("react-native-reanimated", () => require("react-native-reanimated/mock"))
jest.mock("@gorhom/bottom-sheet", () => require("@gorhom/bottom-sheet/mock"))
jest.mock("@/shared/services/product.service", () => ({
    getProducts: jest.fn(),
    getProductsCategories: jest.fn(),
}))

const mockGetProducts = jest.mocked(getProducts)

const Catalog = () => {
    useHomeViewModel()
    return <Filter />
}

/** Digita nos campos de mínimo e máximo, na ordem dada, aplica e devolve os filtros enviados à API. */
const filtersSentAfter = async (typed: ["min" | "max", string][]) => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: Infinity } } })
    await render(<QueryClientProvider client={client}><Catalog /></QueryClientProvider>)
    // O campo de categoria garante um segundo pedido, mesmo quando os preços voltam ao valor inicial.
    await fireEvent.press(await screen.findByText("Áudio"))

    for (const [field, text] of typed) {
        const [min, max] = screen.getAllByPlaceholderText(/^(De|Até)$/)
        await fireEvent.changeText(field === "min" ? min : max, text)
    }
    await fireEvent.press(screen.getByText("Filtrar"))
    await waitFor(() => expect(mockGetProducts).toHaveBeenCalledTimes(2))

    return mockGetProducts.mock.lastCall?.[0].filters
}

describe("filtro de preço", () => {
    beforeEach(() => {
        jest.clearAllMocks()
        useFilterStore.getState().resetFilter()
        mockGetProducts.mockResolvedValue({ data: [], page: 1, perPage: 10, total: 0, totalPages: 1 })
        jest.mocked(getProductsCategories).mockResolvedValue([{ id: 3, name: "Áudio" }])
    })

    it("continua filtrando por mínimo e máximo", async () => {
        const filters = await filtersSentAfter([["min", "10"], ["max", "200"]])
        expect(filters).toMatchObject({ minValue: 10, maxValue: 200 })
    })

    it("apagar o máximo tira o limite", async () => {
        const filters = await filtersSentAfter([["max", "200"], ["max", ""]])
        expect(filters?.maxValue ?? null).toBeNull()
    })

    it("apagar o mínimo tira o limite", async () => {
        const filters = await filtersSentAfter([["min", "10"], ["min", ""]])
        expect(filters?.minValue ?? null).toBeNull()
    })

    it("texto que não é número não vira limite", async () => {
        const filters = await filtersSentAfter([["max", "abc"]])
        expect(filters?.maxValue ?? null).toBeNull()
    })

    it("aceita vírgula nos centavos", async () => {
        const filters = await filtersSentAfter([["max", "49,90"]])
        expect(filters).toMatchObject({ maxValue: 49.9 })
    })
})
