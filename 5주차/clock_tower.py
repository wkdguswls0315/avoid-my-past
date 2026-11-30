"""3번째 미니게임: 'Ⅲ. 멈춘 시계탑' — 5라운드 원형 시계판 아레나 & 대피소·시간 정지 액션."""

from __future__ import annotations

from dataclasses import dataclass
from math import atan2, cos, hypot, pi, sin
from typing import Callable

from pico2d import Image, draw_circle, draw_line, draw_rectangle


SCREEN_WIDTH = 1600
SCREEN_HEIGHT = 900

ARENA_CX = SCREEN_WIDTH / 2.0
ARENA_CY = 442.0
ARENA_RADIUS = 362.0
CORE_RADIUS = 46.0

PLAYER_RADIUS = 16.0
PLAYER_SPEED = 268.0
PLAYER_ACCEL = 1080.0
PLAYER_STOP_ACCEL = 1420.0
SPAWN_GRACE = 1.2
GEAR_PICKUP_RADIUS = 28.0
SAFE_ALCOVE_RADIUS = 32.0
TIME_STOP_DURATION = 1.6
TIME_STOP_COOLDOWN = 6.2
GEAR_COOLDOWN_REDUCTION = 1.5
REVERSE_WARN_TIME = 1.2

SPRITE_FRAME_SIZE = 320
SPRITE_ROWS = {
    "down": 3 * SPRITE_FRAME_SIZE,
    "left": 2 * SPRITE_FRAME_SIZE,
    "right": SPRITE_FRAME_SIZE,
    "up": 0,
}


@dataclass(frozen=True)
class HandSpec:
    length: float
    speed: float        # rad/s (음수 = 시계 방향, 양수 = 반시계 방향)
    start_angle: float  # 초기 각도 (rad)
    thickness: float
    color: tuple[int, int, int]


@dataclass(frozen=True)
class OrbitGearSpec:
    orbit_ratio: float  # ARENA_RADIUS 대비 공전 반지름 비율
    speed: float        # rad/s
    start_angle: float  # rad
    radius: float       # 위험 톱니 반지름


@dataclass
class Shockwave:
    radius: float
    speed: float
    gap_angle: float    # 안전 통로 중심 각도 (rad)
    gap_half: float     # 안전 통로 반폭 (rad)


@dataclass(frozen=True)
class ClockStage:
    title: str
    subtitle: str
    time_limit: float
    hands: tuple[HandSpec, ...]
    gear_polar: tuple[tuple[float, float], ...]   # (반지름 비율 0..1, 각도 deg)
    safe_polar: tuple[tuple[float, float], ...]   # 시계 바늘을 피하는 안전 대피소 위치
    orbit_gears: tuple[OrbitGearSpec, ...] = ()
    wave_interval: float = 0.0   # 0이면 충격파 없음
    wave_speed: float = 148.0
    wave_gap_deg: float = 76.0
    reverse_interval: float = 0.0  # 0이면 시간 역행 없음


CLOCK_STAGES: tuple[ClockStage, ...] = (
    ClockStage(
        title="1라운드 · 깨어나는 초침",
        subtitle="초록 대피소에서 바늘을 피하며 태엽 3개를 모아 중앙 코어로! (SPACE: 시간 정지)",
        time_limit=26.0,
        hands=(
            HandSpec(ARENA_RADIUS - 14, -0.78, pi / 2, 10.0, (248, 122, 102)),
            HandSpec(ARENA_RADIUS * 0.60, 0.46, -pi / 6, 12.0, (244, 198, 102)),
        ),
        gear_polar=(
            (0.74, 90.0),
            (0.72, 210.0),
            (0.74, 330.0),
        ),
        safe_polar=(
            (0.86, 45.0),
            (0.86, 135.0),
            (0.86, 225.0),
            (0.86, 315.0),
        ),
    ),
    ClockStage(
        title="2라운드 · 엇갈리는 톱니",
        subtitle="대피소를 오가며 양날 바늘과 공전 톱니를 피해 태엽 4개를 회수하세요!",
        time_limit=28.0,
        hands=(
            HandSpec(ARENA_RADIUS - 14, -0.88, pi / 2, 10.0, (248, 114, 98)),
            HandSpec(ARENA_RADIUS - 14, 0.62, -pi / 2 + 0.55, 10.0, (198, 134, 250)),
        ),
        gear_polar=(
            (0.76, 45.0),
            (0.48, 135.0),
            (0.76, 225.0),
            (0.48, 315.0),
        ),
        safe_polar=(
            (0.86, 0.0),
            (0.86, 90.0),
            (0.86, 180.0),
            (0.86, 270.0),
        ),
        orbit_gears=(
            OrbitGearSpec(0.54, 0.88, 0.0, 21.0),
            OrbitGearSpec(0.70, -0.76, pi, 21.0),
        ),
    ),
    ClockStage(
        title="3라운드 · 시간의 파동",
        subtitle="대피소는 바늘만 막아줍니다! 파동은 초록 틈새나 SPACE 정지로 돌파하세요!",
        time_limit=30.0,
        hands=(
            HandSpec(ARENA_RADIUS - 14, -0.92, pi / 2, 10.0, (248, 114, 98)),
            HandSpec(ARENA_RADIUS * 0.72, 0.72, pi / 6, 11.0, (246, 186, 96)),
        ),
        gear_polar=(
            (0.78, 90.0),
            (0.50, 180.0),
            (0.78, 270.0),
            (0.50, 0.0),
        ),
        safe_polar=(
            (0.86, 30.0),
            (0.86, 150.0),
            (0.86, 270.0 + 45.0),
        ),
        orbit_gears=(
            OrbitGearSpec(0.60, 0.86, pi / 4, 20.0),
            OrbitGearSpec(0.60, 0.86, pi * 5 / 4, 20.0),
        ),
        wave_interval=4.0,
        wave_speed=148.0,
        wave_gap_deg=76.0,
    ),
    ClockStage(
        title="4라운드 · 역행하는 시계",
        subtitle="예고 후 회전 방향이 뒤집힙니다! 대피소에서 타이밍을 보고 움직이세요!",
        time_limit=32.0,
        hands=(
            HandSpec(ARENA_RADIUS - 14, -1.00, pi / 2, 10.0, (250, 108, 96)),
            HandSpec(ARENA_RADIUS - 14, 0.74, -pi / 6, 10.0, (198, 134, 250)),
            HandSpec(ARENA_RADIUS * 0.52, -1.32, pi * 7 / 6, 11.0, (248, 202, 104)),
        ),
        gear_polar=(
            (0.76, 18.0),
            (0.48, 90.0),
            (0.76, 162.0),
            (0.76, 234.0),
            (0.50, 306.0),
        ),
        safe_polar=(
            (0.86, 60.0),
            (0.86, 195.0),
            (0.86, 330.0),
        ),
        orbit_gears=(
            OrbitGearSpec(0.68, 0.96, pi / 3, 20.0),
            OrbitGearSpec(0.68, 0.96, pi * 4 / 3, 20.0),
        ),
        wave_interval=4.8,
        wave_speed=155.0,
        wave_gap_deg=72.0,
        reverse_interval=6.2,
    ),
    ClockStage(
        title="5라운드 · 멈춘 시간의 심장",
        subtitle="최종 시련! 대피소와 시간 정지를 조합해 모든 기믹을 뚫고 태엽 6개를 모으세요!",
        time_limit=35.0,
        hands=(
            HandSpec(ARENA_RADIUS - 14, -1.10, pi / 2, 10.0, (252, 104, 96)),
            HandSpec(ARENA_RADIUS - 14, 0.82, -pi / 4, 10.0, (204, 132, 255)),
            HandSpec(ARENA_RADIUS * 0.66, -1.45, pi * 5 / 4, 10.0, (124, 228, 246)),
        ),
        gear_polar=(
            (0.76, 30.0),
            (0.48, 90.0),
            (0.76, 150.0),
            (0.48, 210.0),
            (0.76, 270.0),
            (0.48, 330.0),
        ),
        safe_polar=(
            (0.86, 0.0),
            (0.86, 120.0),
            (0.86, 240.0),
        ),
        orbit_gears=(
            OrbitGearSpec(0.46, 1.05, pi / 6, 19.0),
            OrbitGearSpec(0.68, -0.92, pi / 2, 20.0),
            OrbitGearSpec(0.68, -0.92, -pi / 2, 20.0),
        ),
        wave_interval=4.0,
        wave_speed=162.0,
        wave_gap_deg=68.0,
        reverse_interval=5.6,
    ),
)


def _fill(x: float, y: float, width: float, height: float, color: tuple[int, ...]) -> None:
    draw_rectangle(
        int(x), int(y), int(x + width) - 1, int(y + height) - 1, *color, filled=True
    )


def _approach(current: float, target: float, delta: float) -> float:
    if current < target:
        return min(target, current + delta)
    return max(target, current - delta)


def _polar_to_xy(radius_ratio: float, angle_deg: float) -> tuple[float, float]:
    rad = angle_deg * pi / 180.0
    dist = ARENA_RADIUS * radius_ratio
    return ARENA_CX + cos(rad) * dist, ARENA_CY + sin(rad) * dist


def _angle_diff(a: float, b: float) -> float:
    """Return shortest unsigned angular distance in [0, pi]."""
    diff = (a - b + pi) % (2 * pi) - pi
    return abs(diff)


def _point_segment_distance(
    px: float, py: float, ax: float, ay: float, bx: float, by: float
) -> float:
    abx, aby = bx - ax, by - ay
    denom = abx * abx + aby * aby
    if denom <= 1e-9:
        return hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * abx + (py - ay) * aby) / denom))
    cx, cy = ax + abx * t, ay + aby * t
    return hypot(px - cx, py - cy)


class ClockTowerRun:
    """Manage 5-round clock-arena action: hands, safe alcoves, orbit gears, shockwaves, reversals, and time stop."""

    def __init__(self) -> None:
        self.stage_index = 0
        self.elapsed = 0.0
        self.world_clock = 0.0
        self.events: list[tuple[str, float, float]] = []
        self.notice = ""
        self.notice_until = 0.0
        self.gears: list[tuple[float, float]] = []
        self.safe_alcoves: list[tuple[float, float]] = []
        self.collected_gears = 0
        self.hand_angles: list[float] = []
        self.orbit_angles: list[float] = []
        self.waves: list[Shockwave] = []
        self.wave_timer = 0.0
        self.wave_count = 0
        self.direction_sign = 1.0
        self.reverse_timer = 0.0
        self.reverse_warned = False
        self.time_stop_remaining = 0.0
        self.time_stop_cooldown = 0.0
        self.reset_all()

    @property
    def stage(self) -> ClockStage:
        return CLOCK_STAGES[self.stage_index]

    @property
    def stage_count(self) -> int:
        return len(CLOCK_STAGES)

    @property
    def total_gears(self) -> int:
        return len(self.stage.gear_polar)

    @property
    def core_ready(self) -> bool:
        return len(self.gears) == 0

    @property
    def time_stopped(self) -> bool:
        return self.time_stop_remaining > 0.0

    @property
    def time_stop_ready(self) -> bool:
        return not self.time_stopped and self.time_stop_cooldown <= 0.0

    @property
    def reversal_warning(self) -> bool:
        interval = self.stage.reverse_interval
        return interval > 0.0 and (interval - self.reverse_timer) <= REVERSE_WARN_TIME

    @property
    def in_safe_alcove(self) -> bool:
        return any(
            hypot(self.x - ax, self.y - ay) <= SAFE_ALCOVE_RADIUS
            for ax, ay in self.safe_alcoves
        )

    def activate_time_stop(self) -> bool:
        if not self.time_stop_ready:
            return False
        self.time_stop_remaining = TIME_STOP_DURATION
        self.time_stop_cooldown = TIME_STOP_COOLDOWN
        self.notice = f"시간 정지 발동! {TIME_STOP_DURATION:.1f}초 동안 시계가 멈춥니다 (통과 가능)"
        self.notice_until = self.elapsed + TIME_STOP_DURATION + 0.5
        self.events.append(("time_stop", self.x, self.y))
        return True

    def reset_all(self) -> None:
        self.stage_index = 0
        self.begin_round()

    def begin_round(self, notice: str | None = None) -> None:
        st = self.stage
        self.x = ARENA_CX
        self.y = ARENA_CY - 220.0
        self.vx = 0.0
        self.vy = 0.0
        self.facing = "up"
        self.frame = 0
        self.animation_time = 0.0
        self.last_step_frame = 0
        self.elapsed = 0.0
        self.world_clock = 0.0
        self.time_stop_remaining = 0.0
        self.time_stop_cooldown = 0.0
        self.gears = [_polar_to_xy(r, deg) for r, deg in st.gear_polar]
        self.safe_alcoves = [_polar_to_xy(r, deg) for r, deg in st.safe_polar]
        self.collected_gears = 0
        self.hand_angles = [hand.start_angle for hand in st.hands]
        self.orbit_angles = [og.start_angle for og in st.orbit_gears]
        self.waves = []
        self.wave_timer = st.wave_interval * 0.45 if st.wave_interval > 0.0 else 0.0
        self.wave_count = 0
        self.direction_sign = 1.0
        self.reverse_timer = 0.0
        self.reverse_warned = False
        self.notice = st.subtitle if notice is None else notice
        self.notice_until = 4.6

    def _orbit_gear_positions(self) -> list[tuple[float, float, float]]:
        result: list[tuple[float, float, float]] = []
        for og, ang in zip(self.stage.orbit_gears, self.orbit_angles):
            dist = ARENA_RADIUS * og.orbit_ratio
            result.append((ARENA_CX + cos(ang) * dist, ARENA_CY + sin(ang) * dist, og.radius))
        return result

    def update(self, move_x: int, move_y: int, delta_time: float) -> str:
        self.events.clear()
        if delta_time <= 0.0:
            return "playing"
        self.elapsed += delta_time

        if self.time_stop_remaining > 0.0:
            self.time_stop_remaining = max(0.0, self.time_stop_remaining - delta_time)
            world_dt = 0.0
        else:
            self.time_stop_cooldown = max(0.0, self.time_stop_cooldown - delta_time)
            world_dt = delta_time

        self.world_clock += world_dt

        # 시계탑 기믹 진행 (시간 정지 중에는 모두 정지!)
        if world_dt > 0.0:
            st = self.stage
            # 1) 시간 역행 타이머 & 예고
            if st.reverse_interval > 0.0:
                self.reverse_timer += world_dt
                if not self.reverse_warned and (st.reverse_interval - self.reverse_timer) <= REVERSE_WARN_TIME:
                    self.reverse_warned = True
                    self.events.append(("reverse_warn", ARENA_CX, ARENA_CY))
                    self.notice = "시간 역행 임박! 곧 회전 방향이 뒤집힙니다!"
                    self.notice_until = self.elapsed + REVERSE_WARN_TIME + 0.2
                if self.reverse_timer >= st.reverse_interval:
                    self.reverse_timer -= st.reverse_interval
                    self.reverse_warned = False
                    self.direction_sign *= -1.0
                    self.events.append(("reverse", ARENA_CX, ARENA_CY))
                    self.notice = "시간 역행 발동! 바늘과 톱니가 반대 방향으로 돕니다!"
                    self.notice_until = self.elapsed + 2.0

            # 2) 시계 바늘 & 공전 톱니 회전 갱신
            for idx, hand in enumerate(st.hands):
                self.hand_angles[idx] += hand.speed * self.direction_sign * world_dt
            for idx, og in enumerate(st.orbit_gears):
                self.orbit_angles[idx] += og.speed * self.direction_sign * world_dt

            # 3) 시간 파동(충격파 링) 생성 & 확장
            if st.wave_interval > 0.0:
                self.wave_timer += world_dt
                if self.wave_timer >= st.wave_interval:
                    self.wave_timer -= st.wave_interval
                    gap_angle = (self.wave_count * 1.95 + 0.65) % (2 * pi)
                    gap_half = (st.wave_gap_deg * pi / 180.0) * 0.5
                    self.waves.append(Shockwave(CORE_RADIUS + 8.0, st.wave_speed, gap_angle, gap_half))
                    self.wave_count += 1
                    self.events.append(("wave", ARENA_CX, ARENA_CY))
            next_waves: list[Shockwave] = []
            for wave in self.waves:
                wave.radius += wave.speed * world_dt
                if wave.radius <= ARENA_RADIUS + 10.0:
                    next_waves.append(wave)
            self.waves = next_waves

        # 플레이어 이동
        input_len = hypot(move_x, move_y)
        if input_len:
            target_vx = move_x / input_len * PLAYER_SPEED
            target_vy = move_y / input_len * PLAYER_SPEED
        else:
            target_vx = target_vy = 0.0

        accel = PLAYER_ACCEL if input_len else PLAYER_STOP_ACCEL
        self.vx = _approach(self.vx, target_vx, accel * delta_time)
        self.vy = _approach(self.vy, target_vy, accel * delta_time)

        prev_x, prev_y = self.x, self.y
        nx = self.x + self.vx * delta_time
        ny = self.y + self.vy * delta_time

        dx, dy = nx - ARENA_CX, ny - ARENA_CY
        dist = hypot(dx, dy)
        max_r = ARENA_RADIUS - PLAYER_RADIUS - 10.0
        if dist > max_r and dist > 0.0:
            scale = max_r / dist
            nx = ARENA_CX + dx * scale
            ny = ARENA_CY + dy * scale

        self.x, self.y = nx, ny
        if hypot(self.x - prev_x, self.y - prev_y) > 0.25:
            if abs(move_x) > abs(move_y):
                self.facing = "right" if move_x > 0 else "left"
            elif move_y != 0:
                self.facing = "up" if move_y > 0 else "down"
            self.animation_time += delta_time
            self.frame = int(self.animation_time * 8) % 4
            if self.frame != self.last_step_frame and self.frame in (1, 3):
                self.events.append(("step", self.x, self.y))
            self.last_step_frame = self.frame
        else:
            self.frame = 0
            self.last_step_frame = 0

        # 피격 판정 (초반 무적 & 시간 정지 중에는 위상 통과)
        if self.elapsed >= SPAWN_GRACE and not self.time_stopped:
            sheltered = self.in_safe_alcove

            # A) 시계 바늘 피격 (안전 대피소 안에서는 바늘이 머리 위로 통과!)
            if not sheltered:
                for hand, angle in zip(self.stage.hands, self.hand_angles):
                    sx = ARENA_CX + cos(angle) * (CORE_RADIUS + 8.0)
                    sy = ARENA_CY + sin(angle) * (CORE_RADIUS + 8.0)
                    ex = ARENA_CX + cos(angle) * hand.length
                    ey = ARENA_CY + sin(angle) * hand.length
                    hit_dist = _point_segment_distance(self.x, self.y, sx, sy, ex, ey)
                    if hit_dist <= PLAYER_RADIUS + hand.thickness * 0.55:
                        hx, hy = self.x, self.y
                        self.begin_round("시계 바늘에 스쳤습니다! 초록 대피소나 SPACE 정지를 활용하세요.")
                        self.events.append(("hit", hx, hy))
                        return "reset"

            # B) 공전 위험 톱니 피격
            for ox, oy, orad in self._orbit_gear_positions():
                if hypot(self.x - ox, self.y - oy) <= PLAYER_RADIUS + orad * 0.84:
                    hx, hy = self.x, self.y
                    self.begin_round("공전하는 톱니에 부딪혔습니다! 현재 라운드를 다시 시작합니다.")
                    self.events.append(("hit", hx, hy))
                    return "reset"

            # C) 시간 파동(충격파 링) 피격 (대피소 안에도 밀려옴 — 초록 틈새나 SPACE로 돌파!)
            p_dist = hypot(self.x - ARENA_CX, self.y - ARENA_CY)
            p_ang = atan2(self.y - ARENA_CY, self.x - ARENA_CX)
            for wave in self.waves:
                if abs(p_dist - wave.radius) <= 9.0 + PLAYER_RADIUS * 0.52:
                    if _angle_diff(p_ang, wave.gap_angle) > wave.gap_half:
                        hx, hy = self.x, self.y
                        self.begin_round("시간 파동에 휩쓸렸습니다! 초록 틈새나 SPACE 정지를 활용하세요.")
                        self.events.append(("hit", hx, hy))
                        return "reset"

        # 제한 시간 초과 판정
        if self.elapsed >= self.stage.time_limit:
            hx, hy = self.x, self.y
            self.begin_round("시간이 다 되었습니다! 더 빠르게 태엽을 회수하세요.")
            self.events.append(("timeout", hx, hy))
            return "reset"

        # 부서진 태엽 조각 수집 (수집 시 시간 정지 쿨타임 단축!)
        remaining_gears: list[tuple[float, float]] = []
        for gx, gy in self.gears:
            if hypot(self.x - gx, self.y - gy) <= GEAR_PICKUP_RADIUS:
                self.collected_gears += 1
                self.time_stop_cooldown = max(0.0, self.time_stop_cooldown - GEAR_COOLDOWN_REDUCTION)
                self.events.append(("gear", gx, gy))
            else:
                remaining_gears.append((gx, gy))
        if len(remaining_gears) != len(self.gears):
            self.gears = remaining_gears
            if not self.gears:
                self.notice = "모든 태엽을 모았습니다! 정중앙 시계 코어에 꽂으세요!"
                self.notice_until = self.elapsed + 3.5

        # 모든 태엽 수집 후 중앙 코어 도착 -> 라운드 통과
        if self.core_ready and hypot(self.x - ARENA_CX, self.y - ARENA_CY) <= CORE_RADIUS + 8.0:
            if self.stage_index + 1 >= len(CLOCK_STAGES):
                self.events.append(("clear", ARENA_CX, ARENA_CY))
                return "clear"
            self.events.append(("next", ARENA_CX, ARENA_CY))
            self.stage_index += 1
            self.begin_round()
            return "next"

        return "playing"


def _draw_decorative_gear(
    cx: float, cy: float, radius: float, teeth: int, angle: float, color: tuple[int, int, int]
) -> None:
    draw_circle(cx, cy, int(radius), *color, 64)
    draw_circle(cx, cy, int(radius * 0.55), *color, 52)
    for idx in range(teeth):
        a = angle + idx * (2 * pi / teeth)
        draw_line(
            cx + cos(a) * (radius * 0.55), cy + sin(a) * (radius * 0.55),
            cx + cos(a) * (radius + 12), cy + sin(a) * (radius + 12),
            *color, 68,
        )


def _draw_safe_alcove(ax: float, ay: float, elapsed: float, occupied: bool) -> None:
    """Draw a recessed emerald-brass bunker that shields the player from sweeping hands."""
    pulse = 0.5 + 0.5 * sin(elapsed * 3.8 + ax * 0.02)
    r = int(SAFE_ALCOVE_RADIUS)
    fill_col = (26, 68, 66) if occupied else (18, 42, 46)
    rim_col = (126, 248, 202) if occupied else (92, 198, 168)
    draw_circle(ax, ay, r + 4, 182, 152, 94, 155)
    draw_circle(ax, ay, r, *fill_col, 232, filled=True)
    draw_circle(ax, ay, r, *rim_col, 235 if occupied else 175)
    draw_circle(ax, ay, r - 6, *rim_col, int((95 if occupied else 50) + 30 * pulse))
    # 대피소 중앙 방패 십자 문양
    cross_a = 215 if occupied else 135
    draw_line(ax - 8, ay, ax + 8, ay, *rim_col, cross_a)
    draw_line(ax, ay - 8, ax, ay + 8, *rim_col, cross_a)
    if occupied:
        draw_circle(ax, ay, int(r + 8 + 4 * pulse), 126, 248, 202, int(115 + 60 * pulse))


def _draw_pickup_gear(gx: float, gy: float, elapsed: float) -> None:
    pulse = 0.5 + 0.5 * sin(elapsed * 4.5 + gx * 0.02)
    spin = elapsed * 1.8
    draw_circle(gx, gy, int(22 + 4 * pulse), 255, 206, 92, int(44 + 28 * pulse), filled=True)
    draw_circle(gx, gy, 14, 248, 206, 108)
    draw_circle(gx, gy, 6, 36, 30, 26, filled=True)
    draw_circle(gx, gy, 6, 255, 232, 156)
    for tooth in range(6):
        ang = spin + tooth * (pi / 3)
        tx = gx + cos(ang) * 15
        ty = gy + sin(ang) * 15
        _fill(tx - 3, ty - 3, 6, 6, (255, 224, 128))


def _draw_hazard_gear(
    ox: float, oy: float, radius: float, spin: float, harmless: bool, frozen: bool
) -> None:
    col = (128, 224, 248) if frozen else (246, 92, 92)
    fill_col = (54, 118, 142) if frozen else (112, 34, 42)
    alpha = 110 if (harmless or frozen) else 235
    draw_circle(ox, oy, int(radius + 5), *col, 42 if (harmless or frozen) else 72, filled=True)
    draw_circle(ox, oy, int(radius - 2), *fill_col, alpha, filled=True)
    draw_circle(ox, oy, int(radius), *col, alpha)
    draw_circle(ox, oy, int(radius * 0.38), 28, 22, 30, alpha, filled=True)
    draw_circle(ox, oy, int(radius * 0.38), *col, alpha)
    for tooth in range(8):
        ang = spin + tooth * (pi / 4)
        ix, iy = ox + cos(ang) * (radius - 3), oy + sin(ang) * (radius - 3)
        tx, ty = ox + cos(ang) * (radius + 7), oy + sin(ang) * (radius + 7)
        draw_line(ix, iy, tx, ty, *col, alpha)
        _fill(tx - 2, ty - 2, 5, 5, (*col, alpha))


def _draw_shockwave(wave: Shockwave, harmless: bool, frozen: bool) -> None:
    col = (128, 224, 248) if frozen else (248, 128, 186)
    core_col = (224, 248, 255) if frozen else (255, 222, 240)
    alpha = 110 if (harmless or frozen) else 230
    segments = 64
    step = (2 * pi) / segments
    r = wave.radius
    for idx in range(segments):
        a0 = idx * step
        a1 = (idx + 1) * step
        mid = (a0 + a1) * 0.5
        if _angle_diff(mid, wave.gap_angle) <= wave.gap_half:
            continue
        x0, y0 = ARENA_CX + cos(a0) * r, ARENA_CY + sin(a0) * r
        x1, y1 = ARENA_CX + cos(a1) * r, ARENA_CY + sin(a1) * r
        for dr in (-2.0, 0.0, 2.0):
            draw_line(
                ARENA_CX + cos(a0) * (r + dr), ARENA_CY + sin(a0) * (r + dr),
                ARENA_CX + cos(a1) * (r + dr), ARENA_CY + sin(a1) * (r + dr),
                *col, alpha,
            )
        draw_line(x0, y0, x1, y1, *core_col, alpha)

    # 안전 틈새 양 끝을 밝은 초록빛 표식으로 강조
    for sign in (-1.0, 1.0):
        edge_a = wave.gap_angle + sign * wave.gap_half
        ex = ARENA_CX + cos(edge_a) * r
        ey = ARENA_CY + sin(edge_a) * r
        draw_circle(ex, ey, 6, 118, 246, 198, alpha, filled=True)


def _draw_clock_hand(hand: HandSpec, angle: float, harmless: bool, frozen: bool = False) -> None:
    cos_a, sin_a = cos(angle), sin(angle)
    px, py = -sin_a, cos_a
    start_r = CORE_RADIUS + 6.0
    sx, sy = ARENA_CX + cos_a * start_r, ARENA_CY + sin_a * start_r
    ex, ey = ARENA_CX + cos_a * hand.length, ARENA_CY + sin_a * hand.length

    color = (128, 224, 248) if frozen else hand.color
    outer_alpha = 85 if (harmless or frozen) else 195
    core_alpha = 140 if (harmless or frozen) else 255
    half_w = int(hand.thickness * 0.55)
    for off in range(-half_w, half_w + 1):
        draw_line(
            sx + px * off, sy + py * off,
            ex + px * off, ey + py * off,
            *color, outer_alpha,
        )
    draw_line(sx, sy, ex, ey, 224, 248, 255 if frozen else 220, core_alpha)
    draw_circle(ex, ey, int(hand.thickness * 0.65), *color, core_alpha, filled=True)


def draw_clock_tower(
    menu_font,
    hint_font,
    draw_centered_text: Callable,
    sprite: Image,
    run: ClockTowerRun,
) -> None:
    cx, cy = ARENA_CX, ARENA_CY
    pulse = 0.5 + 0.5 * sin(run.elapsed * 3.4)
    harmless = run.elapsed < SPAWN_GRACE
    frozen = run.time_stopped
    rev_warn = run.reversal_warning and not frozen
    sheltered = run.in_safe_alcove

    # 어두운 시계탑 석실 배경 + 좌우 장식 기어
    _fill(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (14, 14, 22))
    spin_dir = run.direction_sign
    _draw_decorative_gear(220, 620, 118, 12, run.world_clock * 0.22 * spin_dir, (112, 92, 62))
    _draw_decorative_gear(260, 260, 86, 10, -run.world_clock * 0.34 * spin_dir, (92, 82, 64))
    _draw_decorative_gear(1380, 620, 118, 12, -run.world_clock * 0.22 * spin_dir, (112, 92, 62))
    _draw_decorative_gear(1340, 260, 86, 10, run.world_clock * 0.34 * spin_dir, (92, 82, 64))

    # 거대한 원형 시계판 아레나
    rim_col = (248, 136, 212) if (rev_warn and int(run.elapsed * 12) % 2 == 0) else (216, 178, 108)
    draw_circle(cx, cy, int(ARENA_RADIUS + 20), 42, 36, 34, filled=True)
    draw_circle(cx, cy, int(ARENA_RADIUS + 18), 186, 150, 90)
    draw_circle(cx, cy, int(ARENA_RADIUS + 8), 28, 30, 42, filled=True)
    draw_circle(cx, cy, int(ARENA_RADIUS + 2), *rim_col)
    draw_circle(cx, cy, int(ARENA_RADIUS), 22, 26, 38, filled=True)

    # 시간 역행 예고 시 아레나 외곽 맥동 경고 링
    if rev_warn:
        warn_a = int(95 + 85 * (0.5 + 0.5 * sin(run.elapsed * 18.0)))
        draw_circle(cx, cy, int(ARENA_RADIUS - 4), 248, 132, 214, warn_a)
        draw_circle(cx, cy, int(ARENA_RADIUS + 12), 248, 132, 214, warn_a)

    # 시계판 내부 동심원 및 12시간 눈금
    draw_circle(cx, cy, int(ARENA_RADIUS * 0.72), 54, 62, 78)
    draw_circle(cx, cy, int(ARENA_RADIUS * 0.44), 48, 56, 72)
    # 공전 톱니 궤도선 표시
    drawn_tracks: set[int] = set()
    for og in run.stage.orbit_gears:
        track_r = int(ARENA_RADIUS * og.orbit_ratio)
        if track_r not in drawn_tracks:
            drawn_tracks.add(track_r)
            draw_circle(cx, cy, track_r, 118, 62, 74, 110)

    for hour in range(12):
        angle = pi / 2 - hour * (pi / 6)
        major = hour % 3 == 0
        inner_r = ARENA_RADIUS - (42 if major else 26)
        outer_r = ARENA_RADIUS - 8
        col = (224, 186, 114) if major else (136, 122, 94)
        draw_line(
            cx + cos(angle) * inner_r, cy + sin(angle) * inner_r,
            cx + cos(angle) * outer_r, cy + sin(angle) * outer_r,
            *col,
        )
        if major:
            px, py = -sin(angle) * 2.0, cos(angle) * 2.0
            draw_line(
                cx + cos(angle) * inner_r + px, cy + sin(angle) * inner_r + py,
                cx + cos(angle) * outer_r + px, cy + sin(angle) * outer_r + py,
                *col,
            )

    # 시계 바늘을 피할 수 있는 안전 대피소들 (바닥에 매립되어 바늘이 위로 지나감!)
    for ax, ay in run.safe_alcoves:
        occupied = hypot(run.x - ax, run.y - ay) <= SAFE_ALCOVE_RADIUS
        _draw_safe_alcove(ax, ay, run.elapsed, occupied)

    # 정중앙 시계 코어 제단 (태엽 다 모으면 청록빛으로 활성화!)
    core_border = (122, 236, 198) if run.core_ready else (192, 158, 96)
    core_glow = (118, 236, 198) if run.core_ready else (242, 198, 104)
    draw_circle(cx, cy, int(CORE_RADIUS + 6), 36, 34, 42, filled=True)
    draw_circle(cx, cy, int(CORE_RADIUS + 4), *core_border)
    draw_circle(cx, cy, int(CORE_RADIUS - 4), 24, 34, 48, filled=True)
    if run.core_ready:
        draw_circle(cx, cy, int(CORE_RADIUS + 14 + 8 * pulse), *core_glow, int(90 + 70 * pulse))
    draw_circle(cx, cy, int(20 + 6 * pulse), *core_glow, int(60 + 38 * pulse), filled=True)
    draw_circle(cx, cy, 10, 245, 252, 236 if run.core_ready else 146, filled=True)

    # 태엽 조각들
    for gx, gy in run.gears:
        _draw_pickup_gear(gx, gy, run.elapsed)

    # 주인공이 대피소에 들어가 있으면 바늘 아래로 숨은 느낌을 주도록 먼저 그림
    def _draw_player_avatar() -> None:
        if frozen:
            ending_soon = run.time_stop_remaining <= 0.45
            ring_col = (255, 198, 112) if (ending_soon and int(run.elapsed * 16) % 2 == 0) else (124, 234, 255)
            draw_circle(run.x, run.y, 28, *ring_col, 210)
            draw_circle(run.x, run.y, 22, *ring_col, 70, filled=True)
        elif sheltered:
            draw_circle(run.x, run.y, 26, 126, 248, 202, 205)
        elif harmless:
            draw_circle(run.x, run.y, 26, 152, 224, 232, 145)
        draw_circle(run.x, run.y - 14, 14, 10, 10, 14, 150, filled=True)
        sprite.clip_draw(
            run.frame * SPRITE_FRAME_SIZE, SPRITE_ROWS[run.facing],
            SPRITE_FRAME_SIZE, SPRITE_FRAME_SIZE, run.x, run.y + 4, 70, 70,
        )

    if sheltered:
        _draw_player_avatar()

    # 시간 파동(충격파 링)
    for wave in run.waves:
        _draw_shockwave(wave, harmless, frozen)

    # 공전 위험 톱니들
    for idx, (ox, oy, orad) in enumerate(run._orbit_gear_positions()):
        spin = run.world_clock * (3.2 if idx % 2 == 0 else -3.2) * spin_dir
        _draw_hazard_gear(ox, oy, orad, spin, harmless, frozen)

    # 회전 시계 바늘들
    for hand, angle in zip(run.stage.hands, run.hand_angles):
        _draw_clock_hand(hand, angle, harmless, frozen=frozen)

    if not sheltered:
        _draw_player_avatar()

    # 시간 정지 화면 전체 정지 베일 & 테두리
    if frozen:
        ending_soon = run.time_stop_remaining <= 0.45
        border_col = (255, 192, 102) if (ending_soon and int(run.elapsed * 14) % 2 == 0) else (124, 228, 255)
        _fill(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (78, 196, 238, 24))
        edge_a = int(125 + 45 * pulse)
        _fill(0, 0, SCREEN_WIDTH, 8, (*border_col, edge_a))
        _fill(0, SCREEN_HEIGHT - 8, SCREEN_WIDTH, 8, (*border_col, edge_a))
        _fill(0, 0, 8, SCREEN_HEIGHT, (*border_col, edge_a))
        _fill(SCREEN_WIDTH - 8, 0, 8, SCREEN_HEIGHT, (*border_col, edge_a))

    # 상단 HUD 바
    _fill(18, 844, 1564, 46, (22, 20, 26, 238))
    draw_rectangle(18, 844, 1582, 890, 182, 150, 92, filled=False)
    menu_font.draw(36, 867, "Ⅲ. 멈춘 시계탑", (242, 212, 148))
    hint_font.draw(276, 866, f"{run.stage.title} ({run.stage_index + 1}/{run.stage_count})", (232, 220, 196))

    remaining = max(0, int(run.stage.time_limit - run.elapsed + 0.999))
    low_time = remaining <= 7
    time_col = (255, 112, 104) if (low_time and int(run.elapsed * 4) % 2 == 0) else (
        (248, 166, 112) if low_time else (224, 214, 192)
    )
    hint_font.draw(680, 866, f"TIME {remaining:02d}s", time_col)

    gear_text = "코어로 이동!" if run.core_ready else f"태엽 {run.collected_gears}/{run.total_gears}"
    gear_col = (122, 236, 198) if run.core_ready else (255, 214, 110)
    hint_font.draw(824, 866, gear_text, gear_col)

    if run.time_stopped:
        stop_text = f"정지 {run.time_stop_remaining:.1f}s"
        stop_col = (124, 238, 255)
    elif run.time_stop_ready:
        stop_text = "정지[SPACE] 준비"
        stop_col = (132, 236, 232)
    else:
        stop_text = f"정지 충전 {run.time_stop_cooldown:.1f}s"
        stop_col = (156, 168, 182)
    hint_font.draw(984, 866, stop_text, stop_col)

    if run.stage.reverse_interval > 0.0:
        rev_left = max(0.0, run.stage.reverse_interval - run.reverse_timer)
        if rev_warn:
            rev_text = "역행 임박!"
            rev_col = (255, 142, 222)
        else:
            rev_text = f"역행 {rev_left:.1f}s"
            rev_col = (212, 168, 236)
        hint_font.draw(1184, 866, rev_text, rev_col)
    elif sheltered:
        hint_font.draw(1184, 866, "대피소 보호 중", (126, 248, 202))

    draw_centered_text(hint_font, "R 재시작 · ESC 일시정지", 1468, 866, (172, 188, 196))

    # 하단 안내 바
    if run.notice and run.elapsed < run.notice_until:
        _fill(200, 62, 1200, 40, (20, 20, 28, 234))
        draw_rectangle(200, 62, 1400, 102, 182, 150, 92, filled=False)
        draw_centered_text(hint_font, run.notice, SCREEN_WIDTH / 2, 82, (240, 224, 190))

    _fill(340, 14, 920, 34, (18, 20, 28, 224))
    draw_rectangle(340, 14, 1260, 48, 92, 88, 76, filled=False)
    draw_centered_text(
        hint_font,
        "방향키 / WASD 이동   ·   초록 대피소: 바늘 회피   ·   SPACE 시간 정지   ·   R 재시작",
        SCREEN_WIDTH / 2, 31, (180, 190, 198),
    )
