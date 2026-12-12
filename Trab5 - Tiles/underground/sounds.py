# os sons são sintetizados na hora (onda quadrada e ruído, estilo 8-bit),
# sem arquivo nenhum. o SoundBank guarda os sons e o register_sounds só
# assina os eventos que tocam cada um

import math
import random
from array import array
import pygame
from util import EventHandler

RATE = 22050   # taxa que peço ao mixer se ele ainda não estiver aberto

def synth(duration, wave, volume=0.4):
    # monta um Sound a partir de wave(t), que devolve um valor entre -1 e 1.
    # sai em 16 bits e, se o mixer abriu em estéreo, repito cada amostra
    freq, size, channels = pygame.mixer.get_init()
    n = int(freq * duration)          # uso a taxa do mixer, senão o som sai mais agudo e curto
    samples = array("h")
    for i in range(n):
        t = i / freq
        fade = 1 - i / n                       # some no fim pra não estalar
        value = int(32767 * volume * fade * max(-1, min(1, wave(t))))
        samples.extend([value] * channels)
    return pygame.mixer.Sound(buffer=samples.tobytes())

def square(freq, t):
    return 1 if math.sin(2 * math.pi * freq * t) >= 0 else -1

class SoundBank:
    # sons já gerados, por nome
    def __init__(self):
        rng = random.Random(7)
        self.sounds = {
            # picareta na terra: ruído grave e curtinho
            "dig": synth(0.09, lambda t: rng.uniform(-1, 1) * (1 if (t * 900) % 1 < 0.5 else 0.4), 0.25),
            # coleta de minério: duas notas subindo
            "ore": synth(0.28, lambda t: square(988 if t < 0.09 else 1319, t) * 0.6, 0.18),
        }

    def play(self, name):
        sound = self.sounds.get(name)
        if sound: sound.play()

def register_sounds():
    # sem dispositivo de áudio o jogo roda mudo
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init(frequency=RATE, size=-16)
        bank = SoundBank()
    except pygame.error:
        return
    bus = EventHandler()
    bus.subscribe("Dig", lambda info: bank.play("dig"))
    bus.subscribe("OreCollected", lambda _: bank.play("ore"))
