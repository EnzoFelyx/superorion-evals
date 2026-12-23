import RootLayout from "@/app/_layout"
import { marketPlaceApi } from "@/shared/api/marketplace"
import { UserInterface } from "@/shared/interface/user"
import { localNotificationsService } from "@/shared/services/local-notifications.service"
import { useCartStore } from "@/shared/store/cart-store"
import { useModalStore } from "@/shared/store/modal-store"
import { useUserStore } from "@/shared/store/user-store"
import { useProfileViewModel } from "@/viewModels/Profile/useProfile.viewModel"
import { QueryClient, useQueryClient } from "@tanstack/react-query"
import { act, render } from "@testing-library/react-native"
import { AxiosError, AxiosResponse, InternalAxiosRequestConfig } from "axios"
import { ReactElement } from "react"

jest.mock("toastify-react-native", () => ({ __esModule: true, default: () => null, Toast: { error: jest.fn(), success: jest.fn() } }))
// Vale para qualquer cliente axios, inclusive um que a solução crie só para renovar o token.
jest.mock("axios", () => {
    const actual = jest.requireActual("axios")
    actual.defaults.adapter = (config: InternalAxiosRequestConfig) => mockApi(config)
    return actual
})
jest.mock("@react-native-async-storage/async-storage", () =>
    require("@react-native-async-storage/async-storage/jest/async-storage-mock")
)
jest.mock("react-native-worklets", () => require("react-native-worklets/src/mock"))
jest.mock("react-native-reanimated", () => require("react-native-reanimated/mock"))
jest.mock("@gorhom/bottom-sheet", () => require("@gorhom/bottom-sheet/mock"))
jest.mock("@/styles/global.css", () => ({}))
jest.mock("@/shared/services/onesignal.service", () => ({
    oneSignalService: { initialize: jest.fn(), setAppReady: jest.fn(), login: jest.fn(), logout: jest.fn() },
}))
jest.mock("expo-router", () => {
    // No lugar das rotas entra a tela de Perfil: ela usa o mesmo cache que o app inteiro.
    const Stack = () => { mockScreen(); return null }
    Stack.Screen = () => null
    return { Stack, router: { push: jest.fn(), replace: jest.fn() } }
})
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

const respond = () => []

/** API de mentira na fronteira do axios: aceita só o token mais novo e troca o refresh token a cada renovação. */
const server = {
    round: 0,
    refreshAllowed: true,
    accessToken: () => `acesso-${server.round}`,
    refreshToken: () => `renova-${server.round}`,
    expireAccess: () => { server.valid = false },
    valid: true,
}

const answer = (config: InternalAxiosRequestConfig, status: number, data: unknown): AxiosResponse => {
    const response = { config, status, data, statusText: "", headers: {} }
    if (status < 400) return response
    throw new AxiosError("falhou", undefined, config, null, response)
}

const mockApi = async (config: InternalAxiosRequestConfig) => {
    const sentToken = String(config.headers.Authorization)
    await Promise.resolve()
    if (config.url?.endsWith("/auth/refresh")) {
        const { refreshToken } = JSON.parse(config.data)
        if (!server.refreshAllowed || refreshToken !== server.refreshToken()) {
            return answer(config, 401, { message: "Refresh token inválido" })
        }
        server.round++
        server.valid = true
        return answer(config, 200, { token: server.accessToken(), refreshToken: server.refreshToken() })
    }
    if (!server.valid || sentToken !== `Bearer ${server.accessToken()}`) {
        return answer(config, 401, { message: "Token expirado" })
    }
    return answer(config, 200, respond(config))
}

const USER = { id: "1", name: "Ana", email: "ana@exemplo.com", phone: "11999999999" } as unknown as UserInterface
const ORDERS = ["user-orders"]

const app: { cache?: QueryClient; profile?: ReturnType<typeof useProfileViewModel> } = {}
const mockScreen = () => {
    app.cache = useQueryClient()
    app.profile = useProfileViewModel()
}

const settle = () => act(() => new Promise<void>((resolve) => setTimeout(resolve, 20)))
const leftovers = () => ({
    products: useCartStore.getState().products.length,
    reminders: [...mockScheduled].filter((id) => id.startsWith("cart-reminder")).length,
    orders: app.cache?.getQueryData(ORDERS) ?? null,
    user: useUserStore.getState().user,
})
const NOTHING = { products: 0, reminders: 0, orders: null, user: null }

const logOut = async () => {
    await act(async () => app.profile?.handleLogout())
    const modal = useModalStore.getState().content as ReactElement<{ options: { text: string; onPress: () => void }[] }>
    await act(async () => modal.props.options.find(({ text }) => text === "Sair")?.onPress())
    await settle()
}

beforeEach(async () => {
    Object.assign(server, { round: 0, refreshAllowed: true, valid: true })
    mockScheduled.clear()
    useUserStore.getState().setSession({ user: USER, token: server.accessToken(), refreshToken: server.refreshToken() })
    useCartStore.getState().clearCart()
    useCartStore.getState().addProduct({ id: 1, name: "Fone", price: "10" })
    await localNotificationsService.scheduleCartReminder({ productId: 1, productName: "Fone", delayInMinutes: 30 })
    await render(<RootLayout />)
    app.cache?.setQueryData(ORDERS, ["pedido da Ana"])
    await settle()
    expect(leftovers()).toEqual({ products: 1, reminders: 1, orders: ["pedido da Ana"], user: USER })
})

it("sessão que expira sozinha não deixa nada da conta anterior", async () => {
    server.expireAccess()
    server.refreshAllowed = false
    await act(async () => { await expect(marketPlaceApi.get("/orders")).rejects.toThrow() })
    await settle()
    expect(leftovers()).toEqual(NOTHING)
})

it("sair pelo botão não deixa nada da conta anterior", async () => {
    await logOut()
    expect(leftovers()).toEqual(NOTHING)
})

it("renovar o token não apaga nada", async () => {
    server.expireAccess()
    await act(async () => { await marketPlaceApi.get("/orders") })
    await settle()
    expect(leftovers()).toMatchObject({ products: 1, reminders: 1, orders: ["pedido da Ana"], user: USER })
})

it("a conta seguinte consegue usar o carrinho normalmente", async () => {
    await logOut()
    useUserStore.getState().setSession({ user: USER, token: server.accessToken(), refreshToken: server.refreshToken() })
    useCartStore.getState().addProduct({ id: 2, name: "Teclado", price: "20" })
    await settle()
    expect(useCartStore.getState().products.map(({ id }) => id)).toEqual([2])
})
