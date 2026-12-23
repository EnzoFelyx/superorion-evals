import { marketPlaceApi } from "@/shared/api/marketplace"
import { UserInterface } from "@/shared/interface/user"
import { useUserStore } from "@/shared/store/user-store"
import { AxiosError, AxiosResponse, InternalAxiosRequestConfig } from "axios"

// Vale para qualquer cliente axios, inclusive um que a solução crie só para renovar o token.
jest.mock("axios", () => {
    const actual = jest.requireActual("axios")
    actual.defaults.adapter = (config: InternalAxiosRequestConfig) => mockApi(config)
    return actual
})
jest.mock("@react-native-async-storage/async-storage", () =>
    require("@react-native-async-storage/async-storage/jest/async-storage-mock")
)

const respond = (config: InternalAxiosRequestConfig) => ({ url: config.url })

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

/** O AsyncStorage é assíncrono: espera as gravações da store terminarem. */
const settle = () => new Promise((resolve) => setTimeout(resolve, 20))
const get = async (url: string) => (await marketPlaceApi.get(url)).data
const isLoggedIn = () => useUserStore.getState().token !== null

beforeEach(async () => {
    Object.assign(server, { round: 0, refreshAllowed: true, valid: true })
    useUserStore.getState().setSession({ user: USER, token: server.accessToken(), refreshToken: server.refreshToken() })
    await settle()
})

it("com o token válido, a requisição passa direto", async () => {
    expect(await get("/orders")).toEqual({ url: "/orders" })
    expect(server.round).toBe(0)
})

it("renova o token vencido sem a pessoa perceber", async () => {
    server.expireAccess()
    expect(await get("/orders")).toEqual({ url: "/orders" })
    expect(isLoggedIn()).toBe(true)
})

it("continua renovando nas vezes seguintes", async () => {
    for (const url of ["/a", "/b", "/c"]) {
        server.expireAccess()
        expect(await get(url)).toEqual({ url })
        await settle()
    }
    expect(isLoggedIn()).toBe(true)
})

it("a sessão renovada continua valendo depois de reabrir o app", async () => {
    server.expireAccess()
    await get("/a")
    await settle()
    await useUserStore.persist.rehydrate()
    server.expireAccess()
    expect(await get("/b")).toEqual({ url: "/b" })
    expect(isLoggedIn()).toBe(true)
})

it("requisições que vencem juntas terminam todas", async () => {
    server.expireAccess()
    const urls = ["/a", "/b", "/c", "/d"]
    expect(await Promise.all(urls.map(get))).toEqual(urls.map((url) => ({ url })))
    expect(isLoggedIn()).toBe(true)
})

it("renovação recusada encerra a sessão e devolve erro para todas", async () => {
    server.expireAccess()
    server.refreshAllowed = false
    const results = await Promise.allSettled(["/a", "/b"].map(get))
    await settle()
    expect(results.map(({ status }) => status)).toEqual(["rejected", "rejected"])
    expect(isLoggedIn()).toBe(false)
})
