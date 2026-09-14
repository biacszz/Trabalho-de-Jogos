
# Funções e classes "de apoio" usadas pelo jogo inteiro: carregar imagem/som,
# resolver caminho de asset, o barramento de eventos (Observer) e uns helpers
# de matemática (colisão por círculo, clamp). Nada aqui sabe nada sobre
# "space shooter" especificamente — é tudo genérico de propósito.

import os
import pygame

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def asset_path(path):
    """Resolve caminhos de asset a partir da pasta assets/ do projeto.
    As imagens do pacote da Kenney ficam em assets/PNG, enquanto
    fontes/sons ficam direto em assets/Bonus.
    """
    path = path.replace("\\", "/").lstrip("/")
    candidates = [
        os.path.join(BASE_DIR, "assets", path),
        os.path.join(BASE_DIR, "assets", "PNG", path),
        os.path.join(BASE_DIR, "assets", "Bonus", path),
    ]
    for candidate in candidates:
        if os.path.isfile(candidate):
            return candidate
    # Retorna o caminho mais "convencional" (o primeiro) mesmo sem achar nada,
    # assim quem chamou ainda recebe um FileNotFoundError útil (com o caminho
    # certo no erro) em vez de um erro genérico.
    return candidates[0]

def load_image(path, size=None, colorize=None, tint_strength=0.25):
    # .convert_alpha() normalmente já resolve a transparência, mas em
    # alguns drivers de vídeo (ex.: Wayland) a própria tela pode vir com
    # alpha por pixel, e blitar um sprite transparente nela vira um
    # quadrado preto (o alpha do destino é sobrescrito, não misturado).
    # Por garantia, monto a imagem numa Surface 32-bit com SRCALPHA na mão.
    raw = pygame.image.load(asset_path(path)).convert_alpha()
    img = pygame.Surface(raw.get_size(), pygame.SRCALPHA, 32)
    img.blit(raw, (0, 0))

    if size:
        # smoothscale = reescala com suavização (antialiasing), fica melhor
        # que scale() normal quando o tamanho final é bem diferente do original.
        img = pygame.transform.smoothscale(img, size)

    if colorize:
        # "Tingir" a imagem: cria uma camada colorida do tamanho da imagem e
        # multiplica ela em cima (BLEND_RGBA_MULT). Multiplicar em vez de
        # somar (ADD) é importante aqui: onde a imagem original é transparente
        # (alpha 0), multiplicar mantém 0 — então o "tingimento" nunca pinta
        # o fundo que era pra continuar transparente.
        img = img.copy()
        overlay = pygame.Surface(img.get_size(), pygame.SRCALPHA)
        overlay.fill((*colorize, 255))
        img.blit(overlay, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)

    return img


def load_image_or_fallback(path, size=(32, 32), colorize=None, fallback_color=(220, 220, 220)):
    # Mesma coisa que load_image, mas se o arquivo não existir (ou der erro
    # ao carregar) a gente não derruba o jogo inteiro: desenha um círculo
    # colorido no lugar, só pra ter alguma coisa visível na tela.
    try:
        return load_image(path, size, colorize)
    except (pygame.error, FileNotFoundError):
        s = pygame.Surface(size, pygame.SRCALPHA)
        pygame.draw.circle(s, colorize or fallback_color, (size[0]//2, size[1]//2), min(size)//2)
        return s

def load_sound(path):
    # Se o mixer de áudio não inicializou (pode acontecer se o sistema não
    # tiver placa de som disponível, por exemplo), simplesmente não toca som
    # nenhum em vez de quebrar o jogo.
    if not pygame.mixer.get_init():
        return None
    try:
        return pygame.mixer.Sound(asset_path(path))
    except (pygame.error, FileNotFoundError):
        return None

class EventHandler:
    """Barramento de eventos (padrão Observer / Pub-Sub).

    A ideia: em vez de cada objeto do jogo precisar de uma referência direta
    pros outros objetos (o inimigo precisando conhecer o main loop pra avisar
    "eu morri", por exemplo), ele só publica um evento tipo "EnemyKilled" e
    quem tiver interesse (o main.py, o sistema de som, etc.) se inscreve
    naquele tipo de evento e reage. Isso desacopla as partes do jogo — o
    boss.py não precisa saber que main.py existe, só dispara notify().

    É um Singleton (repare no __new__): não importa quantas vezes você
    escreva EventHandler(), sempre volta a MESMA instância, com a mesma
    lista de inscritos — assim qualquer arquivo do projeto "assina" e
    "publica" no mesmo barramento.
    """
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.observers = {}
        return cls._instance

    def subscribe(self, event_type, callback):
        self.observers.setdefault(event_type, [])
        if callback not in self.observers[event_type]:
            self.observers[event_type].append(callback)

    def unsubscribe(self, event_type, callback):
        if event_type in self.observers and callback in self.observers[event_type]:
            self.observers[event_type].remove(callback)

    def notify(self, event_type, data=None):
        # list(...) aqui é de propósito: se um callback, ao ser chamado,
        # se desinscrever (ou inscrever outro) no meio do loop, a gente não
        # quer que isso bagunce a lista original que estamos percorrendo.
        for callback in list(self.observers.get(event_type, [])):
            callback(data)

def circle_collision(p1, r1, p2, r2):
    # Colisão simplificada: dois "círculos" (posição + raio) se tocam se a
    # distância entre os centros for menor que a soma dos raios. É a forma
    # mais barata de detectar colisão, por isso quase todo objeto do jogo
    # (nave, inimigo, bala, meteoro) tem um raio mesmo não sendo redondo.
    return pygame.Vector2(p1).distance_to(pygame.Vector2(p2)) <= r1 + r2

def clamp(value, minimum, maximum):
    # Prende um valor dentro de um intervalo [minimum, maximum].
    return max(minimum, min(maximum, value))
