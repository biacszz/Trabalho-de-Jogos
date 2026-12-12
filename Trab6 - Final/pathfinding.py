# dijkstra no mapa da expedição.
#
# o grafo não existe montado: cada célula transitável é um vértice, ligado
# aos 4 vizinhos (sem diagonal, assim o custo de uma rota é só a soma dos
# terrenos e fica fácil de conferir na mão). a aresta u -> v custa o terreno
# de v, ou seja, o que se paga é entrar na célula.
#
# não uso A* de propósito: além da rota até um destino, eu preciso do custo
# de todas as células até a base de uma vez só, e o dijkstra sem objetivo já
# entrega isso.

import heapq

INF = float("inf")

class Search:
    # resultado de uma busca. além de dist e prev guardo o rastro (order e
    # pushes) para o modo F1 conseguir reprisar a expansão passo a passo
    def __init__(self, source, to_source):
        self.source = source
        self.to_source = to_source
        self.dist = {source: 0}
        self.ties = {source: 0}      # o custo secundário, só para desempate
        self.prev = {source: None}
        self.order = []          # células na ordem em que saíram do heap
        self.pushes = []         # (passo, célula, custo) a cada entrada no heap

    def reached(self, cell):
        return cell in self.dist

    def cost(self, cell):
        return self.dist.get(cell, INF)

    def path_to(self, goal):
        # volto pelos predecessores até a origem. numa busca to_source o prev
        # aponta para o próximo passo rumo à base, então a lista já sai na
        # ordem da caminhada (do goal até a base)
        if goal not in self.prev:
            return None
        path = []
        cell = goal
        while cell is not None:
            path.append(cell)
            cell = self.prev[cell]
        if not self.to_source:
            path.reverse()
        return path

def dijkstra(world, source, goal=None, to_source=False, weight=None, tie=None):
    # weight troca o custo do terreno (lambda c: 1 dá a rota de menos passos)
    # e tie desempata: comparo (custo, tie) como par, então no empate fica a de menos passos.
    # to_source inverte as arestas: chegando em v a partir de u, pago o
    # terreno de u, porque na caminhada de verdade é v -> u. assim dist[v] vira
    # o custo de ir de v até a origem
    weight = weight or world.cost
    tie = tie or (lambda c: 1)
    search = Search(source, to_source)
    dist, ties, prev = search.dist, search.ties, search.prev
    heap = [(0, 0, source)]
    closed = set()
    while heap:
        d, t, u = heapq.heappop(heap)
        # o heapq não tem "diminuir chave", então quando acho um caminho melhor
        # eu só empilho de novo e a entrada velha é ignorada aqui
        if u in closed:
            continue
        closed.add(u)
        search.order.append(u)
        if u == goal:
            break
        for v in world.neighbors(u):
            if v in closed:
                continue
            paid = u if to_source else v
            nd, nt = d + weight(paid), t + tie(paid)
            if (nd, nt) < (dist.get(v, INF), ties.get(v, INF)):
                dist[v], ties[v] = nd, nt
                prev[v] = u
                heapq.heappush(heap, (nd, nt, v))
                search.pushes.append((len(search.order), v, nd))
    return search

class Route:
    # um caminho já escolhido. cells inclui a célula de partida, então os
    # passos são len - 1 e o custo soma só as células em que se entra
    def __init__(self, world, cells):
        self.cells = cells
        self.base = world.base
        self.costs = [world.cost(c) for c in cells[1:]]
        self.cost = sum(self.costs)
        self.steps = len(cells) - 1

    @property
    def goal(self):
        return self.cells[-1]

    def runs_out_at(self, energy):
        # índice em cells da primeira célula que a energia não paga. a rota
        # pode passar pela base, e lá a energia enche de novo igual no jogo
        from world import MAX_ENERGY      # aqui dentro porque world importa este arquivo
        for i, (c, cell) in enumerate(zip(self.costs, self.cells[1:])):
            energy -= c
            if energy < 0:
                return i + 1
            if cell == self.base:
                energy = MAX_ENERGY
        return None

    def leg(self, energy):
        # (energia que se tem, custo a pagar) do trecho que conta: se a rota
        # passa pela base no meio, a conta recomeça cheia a partir dali
        from world import MAX_ENERGY
        last = max((i for i, c in enumerate(self.cells[1:-1], 1) if c == self.base), default=0)
        if last:
            return MAX_ENERGY, sum(self.costs[last:])
        return energy, self.cost

    def arrival(self, energy):
        # energia com que ele chega no destino, ou None se não chega
        if self.runs_out_at(energy) is not None:
            return None
        have, spend = self.leg(energy)
        return have - spend

def plan(world, start, goal, weight=None, tie=None):
    search = dijkstra(world, start, goal, weight=weight, tie=tie)
    cells = search.path_to(goal)
    return (Route(world, cells) if cells else None), search

class Replay:
    # reprisa uma busca já feita, um fechamento por vez, para o modo F1.
    # depois de k passos: fechadas são as k primeiras de order e a fronteira
    # é o que entrou no heap até ali e ainda não saiu (com o último custo)
    def __init__(self, search):
        self.search = search
        self.k = 0
        self.closed = []
        self.frontier = {search.source: 0}
        self.p = 0

    @property
    def done(self):
        return self.k >= len(self.search.order)

    def step(self):
        if self.done:
            return
        cell = self.search.order[self.k]
        self.k += 1
        self.closed.append(cell)
        self.frontier.pop(cell, None)
        pushes = self.search.pushes
        while self.p < len(pushes) and pushes[self.p][0] <= self.k:
            _, c, cost = pushes[self.p]
            self.frontier[c] = cost
            self.p += 1

    def advance(self, n):
        for _ in range(n):
            self.step()

    def finish(self):
        while not self.done:
            self.step()
