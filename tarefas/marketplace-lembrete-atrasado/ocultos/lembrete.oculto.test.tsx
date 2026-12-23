import { useCartCardViewModel } from "@/viewModels/Cart/components/CartCard/useCartCard.viewModel"
import { useCartFooterViewModel } from "@/viewModels/Cart/components/CartFooter/useCartFooter.viewModel"
import { useProfileViewModel } from "@/viewModels/Profile/useProfile.viewModel"
import { marketPlaceApi } from "@/shared/api/marketplace"
import { CreditCard } from "@/shared/interface/credit.card"
import { localNotificationsService } from "@/shared/services/local-notifications.service"
import { useCartStore } from "@/shared/store/cart-store"
import { useModalStore } from "@/shared/store/modal-store"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { act, renderHook } from "@testing-library/react-native"
import { PropsWithChildren, ReactElement } from "react"

jest.mock("toastify-react-native", () => ({ __esModule: true, default: () => null, Toast: { error: jest.fn(), success: jest.fn() } }))
jest.mock("@react-native-async-storage/async-storage", () =>
    require("@react-native-async-storage/async-storage/jest/async-storage-mock")
)
jest.mock("expo-router", () => ({ router: { push: jest.fn(), replace: jest.fn() } }))
// Agenda de notificações do aparelho.
const mockScheduled = new Set<string>()
jest.mock("expo-notifications", () => ({
    setNotificationHandler: jest.fn(),
    getPermissionsAsync: async () => ({ status: "granted" }),
    requestPermissionsAsync: async () => ({ status: "granted" }),
    setNotificationChannelAsync: jest.fn(),
    getLastNotificationResponse: () => null,
    addNotificationResponseReceivedListener: () => ({ remove: jest.fn() }),
    scheduleNotificationAsync: async ({ identifier }: { identifier: string }) => { mockScheduled.add(identifier) },
    cancelScheduledNotificationAsync: async (id: string) => { mockScheduled.delete(id) },
    cancelAllScheduledNotificationsAsync: async () => { mockScheduled.clear() },
    getAllScheduledNotificationsAsync: async () => [...mockScheduled].map((identifier) => ({ identifier, content: { data: {} } })),
    AndroidImportance: { HIGH: 4 },
    SchedulableTriggerInputTypes: { TIME_INTERVAL: "timeInterval" },
}))

const settle = () => act(() => new Promise<void>((resolve) => setTimeout(resolve, 20)))
const reminders = () => [...mockScheduled].filter((id) => id.startsWith("cart-reminder"))

const addToCart = async (id: number) => {
    useCartStore.getState().addProduct({ id, name: `Produto ${id}`, price: "10" })
    await localNotificationsService.scheduleCartReminder({ productId: id, productName: `Produto ${id}`, delayInMinutes: 30 })
}

const open = async <T,>(useViewModel: () => T) => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: Infinity } } })
    const wrapper = ({ children }: PropsWithChildren) => <QueryClientProvider client={client}>{children}</QueryClientProvider>
    const { result } = await renderHook(useViewModel, { wrapper })
    return result
}

beforeEach(async () => {
    marketPlaceApi.defaults.adapter = async (config) => ({ config, status: 200, statusText: "", headers: {}, data: [] })
    useCartStore.getState().clearCart()
    await settle()
    mockScheduled.clear()
    await addToCart(1)
    await addToCart(2)
    expect(reminders()).toHaveLength(2)
})

it("comprar cancela o lembrete de todos os produtos", async () => {
    const footer = await open(useCartFooterViewModel)
    await act(async () => footer.current.setSelectedCreditCard({ id: 1 } as CreditCard))
    await act(async () => { await footer.current.submmitOrderMutation() })
    await settle()
    expect(useCartStore.getState().products).toEqual([])
    expect(reminders()).toEqual([])
})

it("tirar um produto cancela só o lembrete dele", async () => {
    const card = await open(useCartCardViewModel)
    await act(async () => card.current.handleDecrement(1, 1))
    await settle()
    expect(useCartStore.getState().products.map(({ id }) => id)).toEqual([2])
    expect(reminders()).toEqual(["cart-reminder-2"])
})

it("diminuir a quantidade mantém o lembrete", async () => {
    const card = await open(useCartCardViewModel)
    await act(async () => card.current.handleIncrement(1, 1))
    await act(async () => card.current.handleDecrement(1, 2))
    await settle()
    expect(reminders()).toHaveLength(2)
})

it("sair da conta cancela os lembretes", async () => {
    const profile = await open(useProfileViewModel)
    await act(async () => profile.current.handleLogout())
    const modal = useModalStore.getState().content as ReactElement<{ options: { text: string; onPress: () => void }[] }>
    await act(async () => modal.props.options.find(({ text }) => text === "Sair")?.onPress())
    await settle()
    expect(reminders()).toEqual([])
})
