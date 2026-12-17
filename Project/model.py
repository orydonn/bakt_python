from collections import deque
from dataclasses import dataclass
from math import sqrt
from random import Random, getrandbits

import numpy as np
from pygame import Vector2

RADIUS, HZ = 270, 20
LOW, HIGH = np.array([1, 15, 40]), np.array([4, 45, 180])
rng = np.random.default_rng()


@dataclass
class Settings:
    count: int = 40
    food: int = 12
    chance: int = 5
    strength: int = 10
    seconds: int = 30
    generations: int = 50
    inherit: bool = True


def population(count: int) -> np.ndarray:
    traits = rng.uniform(LOW, HIGH, (count, 3))
    weights = rng.normal(0, 0.7, (count, 36))
    return np.column_stack((traits, weights))


def point(random: Random, radius: float) -> Vector2:
    return Vector2(radius * sqrt(random.random()), 0).rotate(random.uniform(0, 360))


class Food(list[Vector2]):
    def add(self, amount: int, random: Random) -> None:
        for i in range(amount):
            if i % 5 == 0:
                center = point(random, RADIUS - 28)
            self.append(center + point(random, 24))


class Bacterium:
    def __init__(self, number: int, genes: np.ndarray, parent: int, random: Random):
        self.number, self.parent, self.genes = number, parent, genes
        self.speed, self.size, self.sight = genes[:3].tolist()
        self.w1, self.w2 = genes[3:27].reshape(4, 6), genes[27:].reshape(6, 2)
        self.pos = point(random, RADIUS - self.size / 2)
        self.direction = Vector2(1, 0).rotate(random.uniform(0, 360))
        self.trail = deque(maxlen=10)
        self.energy, self.eaten, self.age = 100.0, 0, 0

    @property
    def score(self) -> float:
        return self.eaten * 5 + self.age / HZ

    def step(self, food: Food) -> None:
        target = min(food, key=self.pos.distance_squared_to, default=None)
        distance = self.pos.distance_to(target) if target is not None else float('inf')
        if self.age % 2 == 0:
            angle, fraction = 0, 1
            if distance < self.sight:
                angle = (self.direction.angle_to(target - self.pos) + 180) % 360 - 180
                fraction = distance / self.sight
            inputs = [angle / 180, fraction, 1 - self.pos.length() / RADIUS, self.energy / 100]
            turn, thrust = np.tanh(np.tanh(inputs @ self.w1) @ self.w2)
            self.direction.rotate_ip(45 * turn)
            self.pace = self.speed * (0.6 + 0.4 * thrust)

        if distance <= self.size / 2 + 2:
            food.remove(target)
            self.eaten += 1
            self.energy = min(100, self.energy + 14)
        self.trail.append(self.pos.copy())
        self.pos += self.direction * (44 * self.pace / HZ)
        limit = RADIUS - self.size / 2
        if self.pos.length() > limit:
            self.pos.scale_to_length(limit)
            self.direction.reflect_ip(self.pos)
        self.energy -= (2 + 0.004 * self.size ** 2 + 0.2 * self.pace ** 2 + 0.004 * self.sight) / HZ
        self.age += 1


class Game:
    """Одно поколение. Из тех же генов и seed можно точно повторить его жизнь."""

    def __init__(self, settings: Settings, genes: np.ndarray, generation: int = 1,
                 parents: list[int] | None = None, seed: int | None = None):
        self.settings, self.genes, self.generation = settings, genes, generation
        self.parents = parents or [0] * settings.count
        self.seed = getrandbits(64) if seed is None else seed
        self.random = Random(self.seed)
        self.order_rng = Random(f'order:{self.seed}')
        start = (generation - 1) * settings.count + 1
        self.cells = [Bacterium(start + i, row, self.parents[i], self.random)
                      for i, row in enumerate(genes)]
        self.alive = self.cells.copy()
        self.food = Food()
        self.food.add(3 * settings.food, self.random)
        self.ticks = 0

    def step(self) -> bool:
        if self.ticks % HZ == 0 and self.ticks:
            self.food.add(self.settings.food, self.random)
        self.order_rng.shuffle(self.alive)
        for cell in self.alive:
            cell.step(self.food)
        self.alive = [cell for cell in self.alive if cell.energy > 0]
        self.ticks += 1
        return not self.alive or self.ticks >= self.settings.seconds * HZ

    def next_generation(self) -> 'Game':
        s = self.settings
        ranked = self.cells.copy()
        self.order_rng.shuffle(ranked)
        ranked.sort(key=lambda cell: cell.score, reverse=True)
        parents = ranked[:s.count // 5] * 5
        self.random.shuffle(parents)
        genes = np.array([cell.genes for cell in parents])
        changes = rng.normal(0, s.strength / 100, genes.shape)
        changes[:, :3] *= HIGH - LOW
        genes += changes * (rng.random(genes.shape) < s.chance / 100)
        genes[:, :3] = np.clip(genes[:, :3], LOW, HIGH)
        if not s.inherit:
            genes[:, :2] = rng.uniform(LOW[:2], HIGH[:2], (s.count, 2))
        return Game(s, genes, self.generation + 1, [p.number for p in parents])

    def replay(self) -> 'Game':
        return Game(self.settings, self.genes, self.generation, self.parents, self.seed)
