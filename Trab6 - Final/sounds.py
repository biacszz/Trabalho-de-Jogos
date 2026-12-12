# sons gerados na hora (onda quadrada, estilo 8-bit), sem arquivo. mesma
# estrutura do Trab5: um SoundBank e um register_sounds() que só assina eventos

import math
from array import array
import pygame
from util import EventHandler

RATE = 22050

def synth(duration, wave, volume=0.4):
    # uso a taxa real do mixer, senão o som sai mais agudo e curto, e duplico
    # a amostra se ele abriu em estéreo
    freq, size, channels = pygame.mixer.get_init()
    n = int(freq * duration)
    samples = array("h")
    for i in range(n):
        t = i / freq
        fade = 1 - i / n
        value = int(32767 * volume * fade * max(-1, min(1, wave(t))))
        samples.extend([value] * channels)
    return pygame.mixer.Sound(buffer=samples.tobytes())

def square(freq, t):
    return 1 if math.sin(2 * math.pi * freq * t) >= 0 else -1

def notes(freqs, each):
    return lambda t: square(freqs[min(len(freqs) - 1, int(t / each))], t) * 0.6

class SoundBank:
    def __init__(self):
        self.sounds = {
            # passo: um toque curto, mais grave quanto mais caro o terreno
            "step1": synth(0.04, lambda t: square(520, t), 0.06),
            "step2": synth(0.05, lambda t: square(440, t), 0.06),
            "step4": synth(0.06, lambda t: square(330, t), 0.07),
            "step8": synth(0.08, lambda t: square(220, t), 0.08),
            "collect": synth(0.24, notes((784, 1046), 0.08), 0.14),
            "deposit": synth(0.5, notes((523, 659, 784, 1046), 0.1), 0.14),
            "plan": synth(0.05, lambda t: square(880, t), 0.05),
            "risky": synth(0.16, notes((330, 262), 0.08), 0.10),
            "end": synth(0.9, lambda t: square(392 * (1 - t * 0.5), t) * 0.5, 0.16),
        }

    def play(self, name):
        sound = self.sounds.get(name)
        if sound:
            sound.play()

def register_sounds():
    # sem placa de som o jogo só fica mudo
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init(frequency=RATE, size=-16)
        bank = SoundBank()
    except pygame.error:
        return
    bus = EventHandler()
    bus.subscribe("Step", lambda info: bank.play("step%d" % info["cost"]))
    bus.subscribe("Collected", lambda _: bank.play("collect"))
    bus.subscribe("Deposited", lambda _: bank.play("deposit"))
    bus.subscribe("Planned", lambda info: bank.play("plan" if info["safe"] else "risky"))
    bus.subscribe("Exhausted", lambda _: bank.play("end"))
