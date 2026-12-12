# estado do explorador: onde está, quanta energia tem, o que carrega e o
# andar animado de célula em célula. não desenha nada (isso é do renderer),
# então dá para testar sem janela

from util import EventHandler
from world import MAX_ENERGY

WALK_SPEED = 4.0          # células por segundo na grama
COLLECT_TIME = 0.5
CHEER_TIME = 0.9

class Explorer:
    def __init__(self, world):
        self.world = world
        self.cell = world.base
        self.pos = [float(world.base[0]), float(world.base[1])]
        self.energy = MAX_ENERGY
        self.bag = []             # terrenos de origem dos achados na mochila
        self.deposited = 0        # achados já guardados na base
        self.walked = 0           # passos dados na expedição inteira
        self.spent = 0            # energia gasta na expedição inteira
        self.route = None
        self.index = 0            # posição atual dentro de route.cells
        self.progress = 0.0       # 0..1 entre a célula atual e a próxima
        self.facing = "down"
        self.action = None        # "collect", "cheer" ou "tired"
        self.timer = 0.0
        self.clock = 0.0
        self.alive = True

    @property
    def walking(self):
        return self.route is not None

    def remaining(self):
        # (passos, energia) que faltam na rota atual
        if not self.walking:
            return 0, 0
        return len(self.route.cells) - 1 - self.index, sum(self.route.costs[self.index:len(self.route.cells) - 1])

    def follow(self, route):
        # a rota tem que começar onde o explorador está
        if not self.alive or self.walking or route is None or route.cells[0] != self.cell:
            return False
        if route.steps == 0:
            return False
        self.route, self.index, self.progress = route, 0, 0.0
        self.action = None
        return True

    def stop(self):
        # termina o passo que já começou e para na próxima célula
        if self.walking:
            self.route.cells = self.route.cells[:self.index + 2]

    def next_cell(self):
        return self.route.cells[self.index + 1]

    def update(self, dt):
        self.clock += dt
        if self.action in ("collect", "cheer"):
            self.timer -= dt
            if self.timer > 0:
                return
            self.action = None
        if not self.alive:
            self.timer += dt
            return
        if not self.walking:
            return

        nxt = self.next_cell()
        cost = self.world.cost(nxt)
        if self.progress == 0 and cost > self.energy:
            # não dá para pagar a próxima célula: a expedição acaba aqui
            self.exhaust("energy")
            return
        self.turn_to(nxt)
        # terreno caro também é mais lento, para o custo ficar visível
        self.progress += dt * WALK_SPEED / cost ** 0.5
        a = self.route.cells[self.index]
        t = min(self.progress, 1.0)
        self.pos = [a[0] + (nxt[0] - a[0]) * t, a[1] + (nxt[1] - a[1]) * t]
        if self.progress >= 1.0:
            self.index += 1
            self.progress = 0.0
            self.enter(nxt)
            if self.walking and self.index == len(self.route.cells) - 1:
                self.arrive()

    def turn_to(self, cell):
        dx, dy = cell[0] - self.cell[0], cell[1] - self.cell[1]
        self.facing = {(1, 0): "right", (-1, 0): "left", (0, 1): "down", (0, -1): "up"}.get((dx, dy), self.facing)

    def enter(self, cell):
        # a energia cai na hora em que o pé entra na célula, com o mesmo custo
        # que o dijkstra somou, então o estimado e o gasto sempre batem
        cost = self.world.cost(cell)
        self.cell = cell
        self.pos = [float(cell[0]), float(cell[1])]
        self.energy -= cost
        self.spent += cost
        self.walked += 1
        bus = EventHandler()
        bus.notify("Step", {"cell": cell, "cost": cost})
        if cell in self.world.resources:
            kind = self.world.resources.pop(cell)
            self.bag.append(kind)
            self.action, self.timer = "collect", COLLECT_TIME
            bus.notify("Collected", {"cell": cell, "kind": kind})
        if cell == self.world.base:
            self.deposit()
        elif self.energy <= 0:
            self.exhaust("energy")

    def deposit(self):
        bus = EventHandler()
        if self.bag:
            self.deposited += len(self.bag)
            bus.notify("Deposited", {"cell": self.cell, "count": len(self.bag)})
            self.bag = []
            self.action, self.timer = "cheer", CHEER_TIME
        self.energy = MAX_ENERGY
        bus.notify("Rested", {"cell": self.cell})

    def arrive(self):
        self.route = None
        # parado longe da base sem energia para voltar não tem mais saída
        if self.alive and self.cell != self.world.base and self.energy < self.world.return_cost(self.cell):
            self.exhaust("stranded")

    def exhaust(self, reason):
        self.route = None
        self.alive = False
        self.action, self.timer = "tired", 0.0
        self.bag = []
        EventHandler().notify("Exhausted", {"cell": self.cell, "reason": reason})
