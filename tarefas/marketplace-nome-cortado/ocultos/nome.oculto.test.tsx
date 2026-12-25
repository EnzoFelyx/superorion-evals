import { ProductInterface } from "@/shared/interface/product"
import { ProductCard } from "@/viewModels/Home/components/ProductCard"
import { render } from "@testing-library/react-native"

jest.mock("@expo/vector-icons", () => ({ Ionicons: () => null }))
jest.mock("@/shared/services/local-notifications.service", () => ({ localNotificationsService: {} }))
jest.mock("expo-router", () => ({ router: { push: jest.fn() } }))

const LIMIT = 22
const open = (name: string) =>
    render(<ProductCard product={{ id: 1, name, value: "10", averageRating: 4 } as unknown as ProductInterface} />)

it.each(["Mouse", "Teclado sem fio X", "a".repeat(LIMIT - 1), "b".repeat(LIMIT)])("mostra inteiro: %s", async (name) => {
    const screen = await open(name)
    expect(screen.getByText(name)).toBeTruthy()
})

it("corta acima do limite, com reticências", async () => {
    const screen = await open("Cadeira de escritório ergonômica")
    expect(screen.getByText(/^Cadeira de escritório ?(\.\.\.|…)$/)).toBeTruthy()
})
