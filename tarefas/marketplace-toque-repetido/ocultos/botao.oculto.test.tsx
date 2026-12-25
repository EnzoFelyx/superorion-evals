import { Button } from "@/components/Button"
import { render, userEvent } from "@testing-library/react-native"

jest.mock("@expo/vector-icons", () => ({ Ionicons: () => null }))

it("carregando, não aceita toque", async () => {
    const onPress = jest.fn()
    const screen = await render(<Button testID="botao" isLoading onPress={onPress}>Comprar</Button>)
    await userEvent.press(screen.getByTestId("botao"))
    expect(onPress).not.toHaveBeenCalled()
})

it("depois de carregar, volta a aceitar", async () => {
    const onPress = jest.fn()
    const screen = await render(<Button testID="botao" isLoading onPress={onPress}>Comprar</Button>)
    await screen.rerender(<Button testID="botao" isLoading={false} onPress={onPress}>Comprar</Button>)
    await userEvent.press(screen.getByText("Comprar"))
    expect(onPress).toHaveBeenCalledTimes(1)
})

it("sem carregamento, o desativado da tela continua valendo", async () => {
    const onPress = jest.fn()
    const screen = await render(<Button testID="botao" disabled onPress={onPress}>Comprar</Button>)
    await userEvent.press(screen.getByTestId("botao"))
    expect(onPress).not.toHaveBeenCalled()
})
