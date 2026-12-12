# paleta fechada - cores do jogo utilizadas

DEEP_SPACE = (8, 11, 32)          # fundo geral
DARK_NEBULA = (21, 19, 47)        # painéis e interior das peças
NEBULA_PURPLE = (124, 58, 237)    # estrutura e bordas
STARLIGHT = (103, 232, 249)       # flipper esquerdo e energia
COSMIC_PINK = (192, 132, 252)     # flipper direito e objetivos
SOLAR_GOLD = (251, 191, 36)       # multiplicador e bônus
STAR_WHITE = (224, 236, 255)      # textos e bola

def mix(a, b, t):
    # mistura duas cores (t = 0 dá a, t = 1 dá b)
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
