import sys
from pathlib import Path
from zipfile import BadZipFile

import numpy as np
import pygame as pg
from pygame import Vector2, draw

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from Project.model import HIGH, HZ, LOW, Game, Settings, population
from Project.view import (BG, FAST, GOLD, INK, LINE, MINT, MUTED, PANEL, SIZE, SLOW,
                          bacterium, bar, chart, dish, panel, render, screen, text)

RESULTS = Path(__file__).resolve().parents[1] / 'results'
SAVE = RESULTS / 'population.npy'
CENTER = Vector2(394, 361)
PRESETS = {'Изобилие': 24, 'Обычная': 12, 'Голод': 3, 'Своя': None}
TRAITS = ('Скорость', 'Размер', 'Зрение')


def timer(seconds: int) -> str:
    return f'{seconds // 60}:{seconds % 60:02}'


class App:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.state, self.preset, self.notice = 'setup', 'Обычная', ''
        self.s = Settings()
        self.game = Game(self.s, population(self.s.count))
        self.fast = self.loaded = self.paused = False
        self.drag = self.click = None

    def button(self, label: str, rect: tuple, active: bool = False, primary: bool = False) -> bool:
        box = pg.Rect(rect)
        hover = box.collidepoint(self.mouse)
        fill = '#214b53' if hover else '#163d3c' if active else PANEL
        panel(rect, MINT if primary else fill, MINT if active or primary or hover else LINE, 12)
        text(label, *box.center, 15, BG if primary else INK, primary, 'center')
        return self.click is not None and box.collidepoint(self.click)

    def toggle(self, x: int, label: str, on: bool) -> bool:
        if self.click and pg.Rect(x, 555, min(310, 573 - x), 36).collidepoint(self.click):
            on = not on
        draw.rect(screen, MINT if on else LINE, (x, 561, 44, 24), border_radius=12)
        draw.aacircle(screen, INK, (x + (32 if on else 12), 573), 9)
        text(label, x + 54, 573, 14)
        return on

    def slider(self, y: int, label: str, value: int, low: int, high: int,
               step: int = 1, unit: str = '') -> int:
        if self.click and pg.Rect(33, y - 10, 552, 28).collidepoint(self.click):
            self.drag = y
        if self.drag == y:
            ratio = min(1, max(0, (self.mouse.x - 44) / 529))
            value = low + round(ratio * (high - low) / step) * step
            self.preset = 'Своя'
        text(label, 44, y - 18)
        shown = f'{value / 100:.2f}'.replace('.', ',') if unit == 'fraction' else f'{value}{unit}'
        text(shown, 573, y - 18, bold=True, align='midright')
        progress = (value - low) / (high - low)
        bar(44, y, 529, progress)
        pos = (44 + round(529 * progress), y + 3)
        draw.aacircle(screen, MINT, pos, 10)
        draw.aacircle(screen, INK, pos, 7)
        return value

    def load(self) -> None:
        try:
            genes = np.load(SAVE, allow_pickle=False)
            if (not isinstance(genes, np.ndarray) or genes.ndim != 2 or genes.shape[1] != 39
                    or len(genes) not in range(10, 101, 5) or genes.dtype != float
                    or not np.isfinite(genes).all() or (genes[:, :3] < LOW).any()
                    or (genes[:, :3] > HIGH).any()):
                raise ValueError
            self.s.count = len(genes)
            self.game = Game(self.s, genes)
            self.loaded, self.preset, self.notice = True, 'Своя', ''
        except FileNotFoundError:
            self.notice = 'Сначала завершите хотя бы одну симуляцию.'
        except (OSError, EOFError, ValueError, BadZipFile):
            self.notice = 'Не удалось прочитать results/population.npy.'

    def setup(self) -> None:
        text('Новая симуляция', 44, 49, 30, bold=True)
        text('Выберите условия для первого поколения', 44, 87, 16, MUTED)
        text('ГОТОВАЯ СРЕДА', 44, 141, 13, MUTED, True)
        s = self.s
        old_food = s.food
        for i, (name, rate) in enumerate(PRESETS.items()):
            if self.button(name, (44 + i * 135, 162, 124, 40), self.preset == name):
                self.preset = name
                if rate is not None:
                    s.food = rate
        s.count = self.slider(247, 'Бактерий в поколении', s.count, 10, 100, 5)
        s.food = self.slider(301, 'Еда, крупинок в секунду', s.food, 0, 30)
        s.chance = self.slider(355, 'Вероятность мутации', s.chance, 0, 20, unit=' %')
        s.strength = self.slider(409, 'Сила мутации', s.strength, 0, 30, unit='fraction')
        s.seconds = self.slider(463, 'Длительность поколения', s.seconds, 5, 60, 5, ' с')
        s.generations = self.slider(517, 'Число поколений', s.generations, 30, 100, 5)
        if s.count != len(self.game.cells):
            self.game, self.loaded = Game(s, population(s.count)), False
        elif s.food != old_food:
            self.game = self.game.replay()
        s.inherit = self.toggle(44, 'Наследовать размер и скорость', s.inherit)
        self.fast = self.toggle(359, 'Быстрый режим', self.fast)
        if self.button('Запустить эволюцию', (44, 622, 280, 56), primary=True):
            self.state, self.speed = 'live', 16 if self.fast else 1
            self.elapsed = self.pending = 0.0
            self.history, self.selected, self.champion = [], None, None
            self.first = self.game.genes[:, :3]
            self.start = self.first.mean(axis=0)
            self.notice = ''
        if self.button('Загрузить популяцию', (337, 622, 236, 56)):
            self.load()
        panel((617, 36, 542, 642))
        text('Предпросмотр', 644, 72, 17, bold=True)
        text('поколение 0', 1131, 72, 14, MUTED, align='midright')
        dish(self.game, Vector2(888, 342), size=490)
        info = 'Загружена последняя популяция' if self.loaded else 'Гены случайны, отбор ещё не начался'
        text(info, 888, 606, 15, MUTED, align='center')
        text(self.notice or 'Попробуйте «Голод». Кто выживет, крупные или мелкие?',
             888, 640, 15, GOLD if self.notice else INK, align='center')

    def advance(self, dt: float) -> None:
        self.pending += dt * self.speed * HZ
        while self.pending >= 1:
            self.pending -= 1
            if self.state == 'live':
                self.elapsed += 1 / (HZ * self.speed)
            if not self.game.step():
                continue
            if self.state == 'replay':
                self.state = 'results'
                return
            game = self.game
            best = max(game.cells, key=lambda cell: cell.score)
            if not self.champion or best.score > self.champion.score:
                self.champion, self.record = best, game
            self.history.append((best.score, np.mean([cell.score for cell in game.cells])))
            if game.generation == self.s.generations:
                self.finish()
                return
            self.plot = render(chart(378, 210, self.history))
            self.game, self.selected = game.next_generation(), None

    def live(self) -> None:
        g, s = self.game, self.s
        replay = self.state == 'replay'
        if self.click and not replay and self.click.distance_to(CENTER) < 280:
            pos = self.click - CENTER
            self.selected = min((c for c in g.alive if c.pos.distance_to(pos) < c.size / 2 + 6),
                                key=lambda c: c.pos.distance_to(pos), default=None)
        dish(g, CENTER, self.selected)
        text('Повтор' if replay else 'Поколение', 36, 23, 14, MINT if replay else MUTED)
        text(f'{g.generation} / {s.generations}', 36, 50, 25, bold=True)
        for x, w, label in [(165, 151, f'Живы {len(g.alive)} / {s.count}'), (328, 105, f'Еда {len(g.food)}')]:
            panel((x, 23, w, 35), radius=20)
            text(label, x + w // 2, 41, 14, align='center')
        text('Время поколения', 458, 27, 14, MUTED)
        bar(458, 48, 177, g.ticks / HZ / s.seconds)
        text(f'{timer(g.ticks // HZ)} / {timer(s.seconds)}', 650, 51, 15)
        if self.button('Дальше' if self.paused else 'Пауза', (36, 656, 95, 42), self.paused):
            self.paused = not self.paused
        for i, speed in enumerate((1, 4, 16)):
            if self.button(f'×{speed}', (143 + i * 70, 656, 62, 42), self.speed == speed):
                self.speed = speed
        if replay and self.button('К итогам', (370, 656, 119, 42)):
            self.state = 'results'
        text('Цвет показывает скорость', 544, 652, 14, MUTED)
        for i in range(202):
            draw.line(screen, SLOW.lerp(FAST, i / 201), (544 + i, 671), (544 + i, 677))
        text('медленные', 544, 694, 13, MUTED)
        text('быстрые', 746, 694, 13, MUTED, align='midright')
        self.sidebar()

    def sidebar(self) -> None:
        panel((783, 20, 394, 226))
        if self.history:
            screen.blit(self.plot, (791, 28))
        else:
            text('Приспособленность', 807, 50, 17, bold=True)
            text('График появится после отбора', 980, 139, 16, MUTED, align='center')
        panel((783, 260, 394, 198))
        text('Гены популяции', 807, 287, 17, bold=True)
        text('черта — старт', 1152, 287, 13, MUTED, align='midright')
        start, now = self.start, self.game.genes[:, :3].mean(axis=0)
        for i, label in enumerate(TRAITS):
            y = 322 + i * 45
            text(label, 807, y)
            text(f'{start[i]:.1f}  →  {now[i]:.1f}', 1152, y, align='midright')
            bar(807, y + 15, 345, (now[i] - LOW[i]) / (HIGH[i] - LOW[i]))
            x = 807 + 345 * (start[i] - LOW[i]) / (HIGH[i] - LOW[i])
            draw.line(screen, INK, (x, y + 11), (x, y + 25), 2)
        panel((783, 472, 394, 228))
        cell = self.selected
        if not cell:
            text('Бактерия', 807, 501, 17, bold=True)
            text('Нажмите на бактерию в чашке,', 980, 578, 16, MUTED, align='center')
            text('чтобы узнать её гены', 980, 604, 16, MUTED, align='center')
            return
        text(f'Бактерия #{cell.number}', 807, 501, 17, bold=True)
        text('погибла' if cell.energy <= 0 else 'чемпион' if self.state == 'replay' else 'выбрана',
             1152, 501, 14, MUTED, align='midright')
        draw.aacircle(screen, '#112c38', (862, 578), 50)
        bacterium(screen, cell, Vector2(862, 578), True)
        values = [f'{cell.speed:.1f}', f'{cell.size:.1f}', f'{cell.sight:.0f}', str(cell.eaten),
                  f'{cell.age / HZ:.1f} с']
        for i, (key, value) in enumerate(zip((*TRAITS, 'Съела', 'Возраст'), values)):
            text(key, 944, 536 + i * 26, 14, MUTED)
            text(value, 1152, 536 + i * 26, 15, align='midright')
        energy = max(0, cell.energy)
        text(f'Энергия  {energy:.0f} %', 807, 641, 14)
        bar(807, 655, 110, energy / 100)
        parent = f'Родитель #{cell.parent} · поколение {self.game.generation - 1}' if cell.parent else 'Первое поколение'
        text(parent, 807, 681, 13, MUTED)

    def finish(self) -> None:
        self.state, self.last = 'results', self.game.genes[:, :3]
        self.charts = {
            'fitness': chart(646, 302, self.history),
            'size': chart(426, 302, self.history, (self.first[:, 1], self.last[:, 1])),
        }
        self.graphs = [render(fig) for fig in self.charts.values()]
        try:
            RESULTS.mkdir(exist_ok=True)
            np.save(SAVE, self.game.genes)
        except OSError:
            self.notice = 'Не удалось сохранить популяцию в results.'

    def results(self) -> None:
        text('Итоги эволюции', 38, 48, 30, bold=True)
        text(f'{len(self.history)} поколений · среда «{self.preset}» · {timer(int(self.elapsed))}',
             38, 84, 16, MUTED)
        if self.button('Сохранить графики (PNG)', (719, 33, 241, 50)):
            try:
                for name, fig in self.charts.items():
                    fig.savefig(RESULTS / f'{name}.png', dpi=300)
                self.notice = 'Графики сохранены в results/fitness.png и results/size.png'
            except (OSError, ValueError):
                self.notice = 'Не удалось записать графики в results.'
        if self.button('Новая симуляция', (974, 33, 188, 50), primary=True):
            self.reset()
            return
        champ = self.champion
        start, end = self.start, self.last.mean(axis=0)
        speed, size, sight = end / start - 1
        ratio = self.history[-1][0] / self.history[0][0]
        stats = [(f'×{ratio:.2f}', 'лучший результат к старту'), (f'{size:+.0%}', 'средний размер'),
                 (f'{speed:+.0%}', 'средняя скорость'), (f'#{champ.number}', f'чемпион · съедено {champ.eaten}')]
        for i, (value, label) in enumerate(stats):
            x = 38 + i * 285
            panel((x, 115, 269, 88))
            text(value, x + 20, 148, 28, bold=True)
            text(label, x + 20, 181, 14, MUTED)
        for x, plot in zip((38, 720), self.graphs):
            panel((x, 219, plot.width + 16, 318))
            screen.blit(plot, (x + 8, 227))
        panel((38, 553, 763, 134))
        text('Вывод', 60, 580, 17, bold=True)
        text(f'Размер {start[1]:.1f} → {end[1]:.1f}      Скорость {start[0]:.2f} → {end[0]:.2f}      '
             f'Зрение {sight:+.0%}', 60, 614, 16)
        if not self.s.inherit:
            reason = 'Размер и скорость в каждом поколении задавались случайно.'
        elif abs(size) < 0.05:
            reason = 'Средний размер почти не изменился. Попробуйте изменить количество еды.'
        elif size < 0:
            reason = 'Бактерии стали мельче. На поддержание меньшего тела уходит меньше энергии.'
        else:
            reason = 'Бактерии стали крупнее. Теперь они захватывают еду с большего расстояния.'
        text(f'При подаче {self.s.food} крупинок/с средний балл в начале был '
             f'{self.history[0][1]:.1f}, в конце — {self.history[-1][1]:.1f}.', 60, 642, 15, MUTED)
        text(reason, 60, 666, 15, MUTED)
        panel((817, 553, 345, 134))
        bacterium(screen, champ, Vector2(882, 617), True)
        text(f'Чемпион #{champ.number}', 944, 581, 16, bold=True)
        text(f'Поколение {self.record.generation} · {champ.age / HZ:.1f} с', 944, 612, 14, MUTED)
        if self.button('Посмотреть в деле', (943, 635, 197, 36), active=True):
            self.state, self.game = 'replay', self.record.replay()
            self.selected = next(c for c in self.game.cells if c.number == champ.number)
            self.plot = render(chart(378, 210, self.history))
            self.paused, self.speed, self.pending = False, 1, 0
        text(self.notice, 600, 704, 14, MINT, align='center')

    def frame(self, dt: float, scale: float) -> bool:
        self.mouse = Vector2(pg.mouse.get_pos()) / scale
        self.click = None
        for event in pg.event.get():
            if event.type == pg.QUIT:
                return False
            if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
                self.click = self.mouse = Vector2(event.pos) / scale
            if event.type == pg.KEYDOWN:
                if event.key == pg.K_ESCAPE:
                    if self.state == 'setup':
                        return False
                    if self.state == 'replay':
                        self.state = 'results'
                    else:
                        self.reset()
                if event.key == pg.K_SPACE and self.state in ('live', 'replay'):
                    self.paused = not self.paused
        screen.fill(BG)
        if self.state == 'setup':
            self.setup()
            if not pg.mouse.get_pressed()[0]:
                self.drag = None
        elif self.state == 'results':
            self.results()
        else:
            self.live()
            if not self.paused and self.state != 'results':
                self.advance(dt)
        return True


def main() -> None:
    pg.display.init()
    pg.font.init()
    w, h = pg.display.get_desktop_sizes()[0]
    scale = min(1, w / SIZE[0], (h - 70) / SIZE[1])
    window = pg.display.set_mode((int(SIZE[0] * scale), int(SIZE[1] * scale)))
    pg.display.set_caption('Чашка Петри')
    app, clock = App(), pg.time.Clock()
    while app.frame(min(clock.tick(60) / 1000, 0.25), scale):
        pg.transform.smoothscale(screen, window.get_size(), window)
        pg.display.flip()
    pg.quit()


if __name__ == '__main__':
    main()
