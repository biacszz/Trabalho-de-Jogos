import pygame
from grid import Grid, Cell

pygame.init()
pygame.font.init()

WIDTH = 800
HEIGHT = 600
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Sudoku - Trab2")
clock = pygame.time.Clock()

# fontes
font_celula = pygame.font.Font(None, 40)
font_titulo = pygame.font.Font(None, 42)
font_hud = pygame.font.Font(None, 26)
font_ajuda = pygame.font.Font(None, 20)

# numero de celulas
grid_size = (9, 9)
CELL = 56

# criar objetos, adicione eles a lista
grid = Grid(28, 40, [], grid_size, cell_size=CELL, font=font_celula,
            dificuldade="Facil")
objects = [grid]

TECLAS_NUM = {
    pygame.K_1: 1, pygame.K_2: 2, pygame.K_3: 3, pygame.K_4: 4, pygame.K_5: 5,
    pygame.K_6: 6, pygame.K_7: 7, pygame.K_8: 8, pygame.K_9: 9,
    pygame.K_KP1: 1, pygame.K_KP2: 2, pygame.K_KP3: 3, pygame.K_KP4: 4,
    pygame.K_KP5: 5, pygame.K_KP6: 6, pygame.K_KP7: 7, pygame.K_KP8: 8,
    pygame.K_KP9: 9,
}
DIFICULDADES = ["Facil", "Medio", "Dificil"]


def desenha_hud(screen, grid):
    px = grid.x + grid.largura + 24
    screen.blit(font_titulo.render("SUDOKU", True, (240, 238, 232)), (px, 40))

    minutos = int(grid.tempo) // 60
    segundos = int(grid.tempo) % 60
    linhas = [
        ("Nivel", grid.dificuldade),
        ("Pontos", str(grid.pontos)),
        ("Tempo", "%02d:%02d" % (minutos, segundos)),
        ("Erros", str(grid.erros)),
        ("Faltam", str(grid.vazias())),
    ]
    y = 100
    for rotulo, valor in linhas:
        screen.blit(font_hud.render(rotulo, True, (150, 150, 145)), (px, y))
        screen.blit(font_hud.render(valor, True, (245, 243, 236)), (px + 90, y))
        y += 30

    y += 14
    ajuda = [
        "Mouse: clique na celula",
        "Setas: mover selecao",
        "1-9: escrever numero",
        "0 / Del: apagar",
        "N: novo jogo",
        "TAB: trocar dificuldade",
        "ESC: sair",
    ]
    for texto in ajuda:
        screen.blit(font_ajuda.render(texto, True, (160, 158, 152)), (px, y))
        y += 22

    if grid.venceu:
        screen.blit(font_hud.render("COMPLETO!", True, (120, 220, 150)), (px, y + 10))


while True:
    dt = clock.tick(60) / 1000.0

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            exit()
        # uso do mouse e obrigatorio
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if pygame.mouse.get_pressed()[0]:  # 0 botao esquerdo, 2 direito
                grid.clique(event.pos)
            elif pygame.mouse.get_pressed()[2]:
                grid.clique(event.pos)
                grid.digita(0)  # botao direito apaga
        # uso do teclado para controle e obrigatorio
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                exit()
            elif event.key in (pygame.K_UP, pygame.K_w):
                grid.move(-1, 0)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                grid.move(1, 0)
            elif event.key in (pygame.K_LEFT, pygame.K_a):
                grid.move(0, -1)
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                grid.move(0, 1)
            elif event.key in TECLAS_NUM:
                grid.digita(TECLAS_NUM[event.key])
            elif event.key in (pygame.K_0, pygame.K_KP0,
                               pygame.K_BACKSPACE, pygame.K_DELETE):
                grid.digita(0)
            elif event.key == pygame.K_n:
                grid.novo_jogo()
            elif event.key == pygame.K_TAB:
                i = DIFICULDADES.index(grid.dificuldade)
                grid.novo_jogo(DIFICULDADES[(i + 1) % len(DIFICULDADES)])

    # atualiza
    for o in objects:
        o.update(dt)

    # Desenha
    screen.fill((30, 30, 30))
    for o in objects:
        o.draw(screen)
    desenha_hud(screen, grid)
    pygame.display.flip()
