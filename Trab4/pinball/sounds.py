import pygame
from util import EventHandler, load_sound

class SoundBank:
    # sons carregados por um nome curto, aí o resto só chama bank.play("bumper")
    NAMES = ("bumper", "sling", "core", "star", "boost", "launch", "lost", "gameover", "multiplier")

    def __init__(self):
        self.sounds = {name: load_sound(name + ".ogg") for name in self.NAMES}

    def play(self, name):
        sound = self.sounds.get(name)
        # se o som não carregou é None e só não toca
        if sound: sound.play()

def register_sounds():
    # sem placa de som desiste quieto em vez de travar o jogo
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init()
    except pygame.error:
        return
    bank = SoundBank()
    bus = EventHandler()
    # cada evento ligado a um som
    bus.subscribe("BumperHit", lambda _: bank.play("bumper"))
    bus.subscribe("SlingshotHit", lambda _: bank.play("sling"))
    bus.subscribe("AsteroidHit", lambda _: bank.play("core"))
    bus.subscribe("CoreOverload", lambda _: bank.play("multiplier"))
    bus.subscribe("StarCollected", lambda _: bank.play("star"))
    bus.subscribe("Boost", lambda _: bank.play("boost"))
    bus.subscribe("BallLaunched", lambda _: bank.play("launch"))
    bus.subscribe("BallLost", lambda _: bank.play("lost"))
    bus.subscribe("GameOver", lambda _: bank.play("gameover"))
    bus.subscribe("MultiplierUp", lambda _: bank.play("multiplier"))
