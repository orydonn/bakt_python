from functools import cache
from math import sin
from pathlib import Path
from random import Random

import matplotlib as mpl
import numpy as np
import pygame as pg
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from pygame import Color, Vector2, draw

from Project.model import RADIUS, Bacterium, Game, point

BG, PANEL, LINE = '#0a131b', '#101f2a', '#233b4b'
INK, MUTED, MINT, GOLD = '#edf5fa', '#9eb6c5', '#40cbb6', '#ffad38'
SLOW, FAST = Color('#48d8c6'), Color('#b689ff')
SIZE = 1200, 720
screen = pg.Surface(SIZE)


@cache
def font(size: int, bold: bool) -> pg.font.Font:
    path = Path(mpl.get_data_path()) / 'fonts/ttf'
    return pg.font.Font(path / ('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf'), size)


def text(value: str, x: int, y: int, size: int = 15, color: str = INK,
         bold: bool = False, align: str = 'midleft') -> None:
    label = font(size, bold).render(value, True, color)
    screen.blit(label, label.get_rect(**{align: (x, y)}))


def panel(rect: tuple, fill: str = PANEL, edge: str = LINE, radius: int = 14) -> None:
    draw.rect(screen, fill, rect, border_radius=radius)
    draw.rect(screen, edge, rect, 1, radius)


def bar(x: int, y: int, width: int, fraction: float) -> None:
    draw.rect(screen, LINE, (x, y, width, 7), border_radius=4)
    draw.rect(screen, MINT, (x, y, round(width * fraction), 7), border_radius=4)


@cache
def glass() -> pg.Surface:
    art = pg.Surface((600, 600), pg.SRCALPHA)
    center = Vector2(300, 300)
    for r, color in [(291, '#03080c33'), (286, '#03080c88'), (281, '#3c5d6e'),
                     (275, '#0b1c25'), (273, '#2b4a57')]:
        draw.aacircle(art, color, center, r)
    for r in range(RADIUS + 1, 0, -1):
        draw.circle(art, Color('#1a3e48').lerp('#0f232d', r / 272), center, r)
    random = Random(23)
    for _ in range(430):
        draw.circle(art, '#20404b', center + point(random, RADIUS - 3), 1)
    for start, end in [(106, 160), (87, 100), (303, 324)]:
        draw.aalines(art, '#9bbac6', False,
                     [center + Vector2(278, 0).rotate(-a) for a in range(start, end)])
    return art


@cache
def grain() -> pg.Surface:
    art = pg.Surface((32, 32), pg.SRCALPHA)
    for r in range(16, 0, -1):
        draw.circle(art, (255, 188, 69, (16 - r) ** 2), (16, 16), r)
    draw.rect(art, '#fff0a7', (12, 12, 8, 8), border_radius=3)
    draw.rect(art, '#ffbe49', (13, 13, 6, 6), border_radius=2)
    return pg.transform.rotozoom(art, 25, 0.9)


def bacterium(surface: pg.Surface, cell: Bacterium, pos: Vector2, portrait: bool = False) -> None:
    color = SLOW.lerp(FAST, (cell.speed - 1) / 3)
    pale, dark = color.lerp('white', 0.55), color.lerp('#082736', 0.45)
    w = round(3 * cell.size)
    art = pg.Surface((w * 2, 80), pg.SRCALPHA)
    left, tails = w // 2, round(cell.speed)
    for i in range(tails):
        wave = [(left - t, 40 + sin(t / 4 + cell.age * 0.55 + cell.number) * 5
                 + (i - (tails - 1) / 2) * t / 4) for t in range(left)]
        draw.lines(art, color, False, wave, 3)
    for inset, tint in [(0, pale), (3, dark), (6, color)]:
        draw.rect(art, tint, (left + inset, 21 + inset, w - inset * 2, 38 - inset * 2),
                  border_radius=20)
    draw.line(art, pale, (left + 17, 30), (left + w - 17, 30), 3)
    draw.lines(art, dark, False, [(w * (0.78 + i * 0.05), 42 + 4 * sin(i * 1.6))
                                  for i in range(8)], 3)
    for i in range(round(cell.energy / 34)):
        draw.circle(art, INK, (int(1.25 * w) - 5 * i, 37 + i * 5), 3)
    if w < 75:
        art = pg.transform.smoothscale(art, (2 * w, w + 5))
    angle = 25 if portrait else -cell.direction.as_polar()[1]
    sprite = pg.transform.rotate(art, angle)
    sprite = pg.transform.smoothscale_by(sprite, min(1.1, 62 / w) if portrait else 1 / 3)
    surface.blit(sprite, sprite.get_rect(center=pos), special_flags=pg.BLEND_PREMULTIPLIED)


def dish(game: Game, center: Vector2, selected: Bacterium | None = None, size: int = 600) -> None:
    art = glass().copy()
    origin = Vector2(300, 300)
    for cell in game.alive:
        if len(cell.trail) > 1:
            draw.lines(art, '#21404d', False, [origin + p for p in cell.trail], 5)
    art.blits([(grain(), grain().get_rect(center=origin + p)) for p in game.food])
    for cell in game.alive:
        bacterium(art, cell, origin + cell.pos)
    if size != 600:
        art = pg.transform.smoothscale(art, (size, size))
    screen.blit(art, art.get_rect(center=center))
    if selected and selected.energy > 0:
        pos = center + selected.pos
        radius = Vector2(selected.sight, 0)
        for a in range(0, 360, 6):
            start = pos + radius.rotate(a)
            if start.distance_to(center) <= RADIUS:
                draw.aaline(screen, '#d6edee', start, pos + radius.rotate(a + 3))
        label_y = pos.y + (37 if pos.y < 127 else -37)
        panel((pos.x - 35, label_y - 12, 70, 24), BG, MINT)
        text(f'#{selected.number}', pos.x, label_y, 13, align='center')


def chart(width: int, height: int, scores: list, sizes: tuple | None = None) -> Figure:
    fig = Figure(figsize=(width / 100, height / 100), dpi=100, facecolor=PANEL)
    FigureCanvasAgg(fig)
    small = height < 300
    title = 'Размер бактерий до и после отбора' if sizes else 'Приспособленность'
    if not small and not sizes:
        title += ' по поколениям'
    fig.text(0.04, 1 - 27 / height, title, color=INK, size=11 if small else 12, weight='bold')
    if sizes:
        edges = np.linspace(15, 45, 16)
        counts = [np.histogram(data, edges)[0] for data in sizes]
        for i, (data, values) in enumerate(zip(sizes, counts)):
            ax = fig.add_axes([0.06, 0.54 - i * 0.42, 0.88, 0.27])
            ax.bar(edges[:-1] + 1, values, width=1.85, color=MINT if i else '#607684')
            ax.axvline(np.mean(data), color=INK, ls='--', lw=1)
            ax.set(ylim=(0, np.max(counts) * 1.05), xlim=(15, 45), yticks=[],
                   xticks=[15, 25, 35, 45] if i else [])
            ax.set_title(f'Поколение {len(scores) if i else 1}', loc='left', color=MUTED, size=10)
            ax.set_title(f'В среднем {np.mean(data):.1f}', loc='right', color=INK, size=10)
    else:
        ax = fig.add_axes([44 / width, 31 / height, 1 - 94 / width, 1 - 82 / height])
        ax.grid(axis='y', color=LINE, linewidth=0.7)
        gap = scores[-1][0] - scores[-1][1]
        offset = 6 if gap < np.max(scores) * 0.13 else 0
        x = range(1, len(scores) + 1)
        for values, color, label in zip(zip(*scores), (MINT, GOLD), ('лучшая', 'средняя')):
            ax.plot(x, values, color=color, label=label, lw=1.6)
            ax.scatter(len(x), values[-1], color=color, s=14, clip_on=False)
            ax.annotate(f'{values[-1]:.0f}', (len(x), values[-1]), (7, offset),
                        textcoords='offset points', color=color, va='center', size=9)
            offset = -offset
        fig.legend(loc='upper right', ncol=2, fontsize=9, frameon=False, labelcolor=MUTED,
                   handlelength=1, columnspacing=1, handletextpad=0.4, borderaxespad=0.8)
        ax.set(ylim=(0, np.max(scores) * 1.12), xlim=(1, max(2, len(scores))),
               xticks=np.unique(np.linspace(1, len(scores), 5 if small else 7, dtype=int)))
    for ax in fig.axes:
        ax.set_facecolor(PANEL)
        ax.spines[:].set_visible(False)
        ax.tick_params(colors=MUTED, length=0, labelsize=9)
    return fig


def render(fig: Figure) -> pg.Surface:
    fig.canvas.draw()
    return pg.image.frombuffer(fig.canvas.buffer_rgba(), fig.canvas.get_width_height(), 'RGBA').copy()
