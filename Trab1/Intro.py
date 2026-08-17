# Inicialização
import pygame 
import random
pygame.init()
pygame.font.init()

font = font = pygame.font.Font(None, 50)
Nome = "Ana Beatriz Cosenza"

random.seed(Nome)
x, y =  random.randint(0, 500), random.randint(0, 400)

# trago o render do texto pra cá

texto = font.render(Nome, True, (0, 0, 0))
print("rect =", (x, y, texto.get_width(), texto.get_height()))

# esse rect fica rente à escrita, o ideal é que adicione um espaço extra (usando PAD, que é um recuo)
# idealmente: rect = x - PAD, y - PAD, width + 2*PAD, height + 2*PAD
# assumindo um pad de 6

rect =  (x - 6, y - 6, texto.get_width() + 2*6, texto.get_height() + 2*6)

# pra haver simetria, a largura precisa crescer o dobro do recuo
# ao fazer y - PAD, sobe a borda de cima, e + 2*PAD na altura acaba compensando a "folga" de cima e a de baixo

# Cria a janela
WIDTH   =  800; HEIGHT =  600
screen = pygame.display.set_mode((WIDTH, HEIGHT))  

#loop
while True: 
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            exit()
        # Desenha
        screen.fill((30, 30, 30))
        pygame.draw.rect(screen, (255,255,255), rect)
        screen.blit(texto, (x, y))
        # deixo de renderizar a imagem do texto na hora
        pygame.display.flip()
