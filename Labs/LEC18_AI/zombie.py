import random
import math

import py_trees
from pico2d import (load_image, load_font, draw_rectangle, clamp,
                    get_canvas_width, get_canvas_height)

import common
import game_framework
import game_world

# 좀비 달리기 속력: km/h -> 픽셀/초
PIXEL_PER_METER = (10.0 / 0.3)  # 10 pixel 30 cm
RUN_SPEED_KMPH = 10.0  # Km / Hour
RUN_SPEED_MPM = (RUN_SPEED_KMPH * 1000.0 / 60.0)
RUN_SPEED_MPS = (RUN_SPEED_MPM / 60.0)
RUN_SPEED_PPS = (RUN_SPEED_MPS * PIXEL_PER_METER)

# 좀비 애니메이션 속도: 0.5초에 10프레임
TIME_PER_ACTION = 0.5
ACTION_PER_TIME = 1.0 / TIME_PER_ACTION
FRAMES_PER_ACTION = 10

ANIMATION_NAMES = ['Walk', 'Idle']
TARGET_KEY = 'target_location'
DETECTION_RADIUS = 300
WAYPOINTS = [
    (43, 274), (1118, 274), (1050, 494), (575, 804),
    (235, 991), (575, 804), (1050, 494), (1118, 274),
]


class IsBoyNearby(py_trees.behaviour.Behaviour):
    def __init__(self, zombie):
        super().__init__(name='소년이 근처에 있는가')
        self.zombie = zombie

    def update(self):
        boy = common.boy
        if boy is None or math.hypot(boy.x - self.zombie.x, boy.y - self.zombie.y) > DETECTION_RADIUS:
            self.zombie.speed = 0.0
            self.zombie.state = 'Idle'
            return py_trees.common.Status.FAILURE
        return py_trees.common.Status.SUCCESS


def move_to(zombie, tx, ty):
    zombie.blackboard.set(TARGET_KEY, (tx, ty))
    dx = tx - zombie.x
    dy = ty - zombie.y
    distance = math.hypot(dx, dy)

    if distance <= 1.0:
        zombie.x, zombie.y = tx, ty
        zombie.speed = 0.0
        zombie.state = 'Idle'
        return py_trees.common.Status.SUCCESS

    zombie.dir = math.atan2(dy, dx)
    zombie.speed = RUN_SPEED_PPS
    zombie.state = 'Walk'

    step = min(RUN_SPEED_PPS * game_framework.frame_time, distance)
    zombie.x += math.cos(zombie.dir) * step
    zombie.y += math.sin(zombie.dir) * step
    zombie.x = clamp(0, zombie.x, get_canvas_width())
    zombie.y = clamp(0, zombie.y, get_canvas_height())
    return py_trees.common.Status.RUNNING


class GoToBoy(py_trees.behaviour.Behaviour):
    def __init__(self, zombie):
        super().__init__(name='소년한테 가기')
        self.zombie = zombie

    def update(self):
        boy = common.boy
        if boy is None:
            return py_trees.common.Status.FAILURE
        return move_to(self.zombie, boy.x, boy.y)


class ZombieHasMoreBalls(py_trees.behaviour.Behaviour):
    def __init__(self, zombie):
        super().__init__(name='좀비가 더 많이 먹었는가')
        self.zombie = zombie

    def update(self):
        boy = common.boy
        if boy is None or self.zombie.ball_count <= boy.ball_count:
            return py_trees.common.Status.FAILURE
        return py_trees.common.Status.SUCCESS


class BoyHasMoreBalls(py_trees.behaviour.Behaviour):
    def __init__(self, zombie):
        super().__init__(name='소년이 더 많이 먹었는가')
        self.zombie = zombie

    def update(self):
        boy = common.boy
        if boy is None or boy.ball_count <= self.zombie.ball_count:
            return py_trees.common.Status.FAILURE
        return py_trees.common.Status.SUCCESS


class RunAwayFromBoy(py_trees.behaviour.Behaviour):
    def __init__(self, zombie):
        super().__init__(name='소년에게서 도망가기')
        self.zombie = zombie

    def update(self):
        boy = common.boy
        if boy is None:
            return py_trees.common.Status.FAILURE

        dx = self.zombie.x - boy.x
        dy = self.zombie.y - boy.y
        distance = math.hypot(dx, dy)
        if distance == 0.0:
            dx, dy, distance = 1.0, 0.0, 1.0

        escape_x = clamp(0, self.zombie.x + dx / distance * (DETECTION_RADIUS + 100),
                         get_canvas_width())
        escape_y = clamp(0, self.zombie.y + dy / distance * (DETECTION_RADIUS + 100),
                         get_canvas_height())
        return move_to(self.zombie, escape_x, escape_y)


class SetNextWaypoint(py_trees.behaviour.Behaviour):
    def __init__(self, zombie):
        super().__init__(name='다음 순찰 지점 설정')
        self.zombie = zombie
        self.blackboard = zombie.blackboard

    def update(self):
        tx, ty = WAYPOINTS[self.zombie.patrol_index % len(WAYPOINTS)]
        self.blackboard.set(TARGET_KEY, (tx, ty))
        self.zombie.patrol_index = (self.zombie.patrol_index + 1) % len(WAYPOINTS)
        return py_trees.common.Status.SUCCESS


class MoveToWaypoint(py_trees.behaviour.Behaviour):
    def __init__(self, zombie):
        super().__init__(name='순찰 지점으로 가기')
        self.zombie = zombie
        self.blackboard = zombie.blackboard

    def update(self):
        tx, ty = self.blackboard.get(TARGET_KEY)
        return move_to(self.zombie, tx, ty)


class Zombie:
    images = None
    font = None
    marker_image = None
    blackboard_image = None
    blackboard_font = None

    def load_images(self):
        if Zombie.images is None:
            Zombie.images = {
                name: [load_image(f'./zombie/{name} ({i}).png') for i in range(1, 11)]
                for name in ANIMATION_NAMES
            }
            Zombie.font = load_font('ENCR10B.TTF', 40)
            Zombie.blackboard_font = load_font('ENCR10B.TTF', 18)
            Zombie.marker_image = load_image('hand_arrow.png')
            Zombie.blackboard_image = load_image('blackboard.png')

    def __init__(self, x=None, y=None):
        self.load_images()
        self.x = x if x is not None else random.randint(100, get_canvas_width() - 100)
        self.y = y if y is not None else random.randint(100, get_canvas_height() - 100)
        self.dir = 0.0  # 이동 방향 (라디안)
        self.speed = 0.0
        self.frame = random.randint(0, 9)
        self.state = 'Idle'
        self.ball_count = 0  # 주운 공의 개수
        self.patrol_index = 0

        self.blackboard = py_trees.blackboard.Client(name='Zombie')
        self.blackboard.register_key(key=TARGET_KEY, access=py_trees.common.Access.WRITE)
        self.blackboard.register_key(key=TARGET_KEY, access=py_trees.common.Access.READ)
        self.blackboard.set(TARGET_KEY, WAYPOINTS[0])

        self.behavior_tree = py_trees.composites.Selector(
            name='행동 선택',
            memory=False,
            children=[
                py_trees.composites.Sequence(
                    name='소년 반응',
                    memory=False,
                    children=[
                        IsBoyNearby(self),
                        py_trees.composites.Selector(
                            name='공 개수 비교',
                            memory=False,
                            children=[
                                py_trees.composites.Sequence(
                                    name='추적',
                                    memory=False,
                                    children=[ZombieHasMoreBalls(self), GoToBoy(self)],
                                ),
                                py_trees.composites.Sequence(
                                    name='도망',
                                    memory=False,
                                    children=[BoyHasMoreBalls(self), RunAwayFromBoy(self)],
                                ),
                            ],
                        ),
                    ],
                ),
                py_trees.composites.Sequence(
                    name='순찰',
                    memory=True,
                    children=[SetNextWaypoint(self), MoveToWaypoint(self)],
                ),
            ],
        )

    def update(self):
        dt = game_framework.frame_time
        self.frame = (self.frame + FRAMES_PER_ACTION * ACTION_PER_TIME * dt) % FRAMES_PER_ACTION
        self.behavior_tree.tick_once()

    def draw(self):
        image = Zombie.images[self.state][int(self.frame)]
        if math.cos(self.dir) < 0:  # 왼쪽을 향하고 있으면 좌우 반전
            image.composite_draw(0, 'h', self.x, self.y, 100, 100)
        else:
            image.draw(self.x, self.y, 100, 100)
        Zombie.font.draw(self.x - 10, self.y + 60, f'{self.ball_count}', (0, 0, 255))
        tx, ty = self.blackboard.get(TARGET_KEY)
        Zombie.marker_image.draw(tx + 25, ty - 25)  # 목표 위치 표시
        draw_rectangle(*self.get_bb())
        self.draw_blackboard(tx, ty)

    def draw_blackboard(self, tx, ty):
        x, y = 200, 900
        Zombie.blackboard_image.draw(x, y)
        Zombie.blackboard_font.draw(x - 145, y + 40, 'Blackboard', (255, 255, 255))
        Zombie.blackboard_font.draw(x - 145, y, f'{TARGET_KEY}:', (255, 255, 255))
        Zombie.blackboard_font.draw(x - 145, y - 40, f'({tx}, {ty})', (255, 255, 255))

    # 바운딩 박스: (left, bottom, right, top)
    def get_bb(self):
        return self.x - 50, self.y - 50, self.x + 50, self.y + 50

    def handle_collision(self, group, other):
        if group == 'zombie:ball':
            self.ball_count += 1
