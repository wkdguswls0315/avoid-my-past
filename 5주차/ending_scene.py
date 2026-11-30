"""최종 진실 엔딩 컷신 모듈: 4장면 고화질 일러스트 + 켄 번즈 카메라 + 크로스페이드 + 감성 에필로그."""

from __future__ import annotations

import random
from math import cos, pi, sin
from pathlib import Path
from typing import Callable

import pico2d
from pico2d import Image, draw_circle, draw_line, draw_rectangle, load_image


SCREEN_WIDTH = 1600
SCREEN_HEIGHT = 900

ENDING_TYPE_SPEED = 24.0
ENDING_CROSSFADE = 0.90

# (챕터 제목, 대사 줄 목록, 켄 번즈 (zoom0, zoom1, pan_x0, pan_x1, pan_y0, pan_y1), 파티클 색 팔레트)
ENDING_SCENES: tuple[tuple[str, tuple[str, ...], tuple[float, float, float, float, float, float], tuple[tuple[int, int, int], ...]], ...] = (
    (
        "Ⅰ. 공명하는 세 개의 기억",
        (
            "지하 저장고, 거울의 회랑, 그리고 멈춘 시계탑.",
            "세 개의 기억 보석이 중앙 시계 위에서 하나로 공명하며, 얼어붙어 있던 시간의 봉인이 부서진다.",
        ),
        (1.02, 1.10, -10.0, 12.0, -6.0, 8.0),
        ((108, 226, 224), (206, 152, 252), (248, 208, 118)),
    ),
    (
        "Ⅱ. 마주 선 나의 과거",
        (
            "끝없이 나를 쫓아오던 그림자들은, 사실 내가 외면하고 싶었던 어제의 나 자신이었다.",
            "더는 도망치지 않고 손을 내밀자, 두려웠던 과거의 조각들이 따뜻한 빛이 되어 돌아온다.",
        ),
        (1.08, 1.02, 14.0, -14.0, 4.0, -4.0),
        ((118, 228, 240), (208, 156, 252), (255, 228, 152)),
    ),
    (
        "Ⅲ. 열리는 새벽의 문",
        (
            "멈춰 있던 시계 가방의 초침이 마침내 경쾌하게 째깍거리기 시작한다.",
            "굳게 닫혀 있던 기억의 저택 문이 활짝 열리며, 오랫동안 잊고 있던 눈부신 아침 햇살이 쏟아진다.",
        ),
        (1.02, 1.11, 0.0, 0.0, -12.0, 10.0),
        ((255, 222, 146), (255, 198, 128), (255, 244, 212)),
    ),
    (
        "Ⅳ. 과거를 품고, 내일로",
        (
            "과거는 지우는 것이 아니라, 품고 걸어 나가는 것.",
            "이제는 뒤돌아보지 않는다. 오늘의 내가 내일을 향해 첫 걸음을 내딛는다.",
        ),
        (1.06, 1.00, -14.0, 14.0, 8.0, -6.0),
        ((122, 232, 230), (218, 174, 255), (255, 224, 142)),
    ),
)


def _fill(x: float, y: float, width: float, height: float, color: tuple[int, ...]) -> None:
    draw_rectangle(
        int(x), int(y), int(x + width) - 1, int(y + height) - 1, *color, filled=True
    )


class _EndingEmber:
    __slots__ = ("x", "y", "vx", "vy", "size", "phase", "color")

    def __init__(self, palette: tuple[tuple[int, int, int], ...], random_y: bool = False) -> None:
        self.x = random.uniform(40.0, SCREEN_WIDTH - 40.0)
        self.y = random.uniform(140.0, SCREEN_HEIGHT - 80.0) if random_y else random.uniform(120.0, 220.0)
        self.vx = random.uniform(-16.0, 22.0)
        self.vy = random.uniform(18.0, 48.0)
        self.size = random.uniform(2.5, 5.5)
        self.phase = random.uniform(0.0, 2 * pi)
        self.color = random.choice(palette)


class EndingCutscene:
    """Manage the 4-scene illustrated true ending + epilogue credits screen."""

    def __init__(self, ending_dir: Path) -> None:
        self.images: list[Image | None] = []
        for idx in range(1, len(ENDING_SCENES) + 1):
            img_path = ending_dir / f"ending_{idx}.png"
            if img_path.exists():
                img = load_image(str(img_path))
                pico2d.SDL_SetTextureScaleMode(img.texture, pico2d.SDL_ScaleModeBest)
                self.images.append(img)
            else:
                self.images.append(None)

        self.scene_index = 0
        self.prev_scene_index: int | None = None
        self.scene_elapsed = 0.0
        self.total_elapsed = 0.0
        self.reveal_all = False
        self.last_char_count = 0
        self.epilogue_mode = False
        self.epilogue_elapsed = 0.0
        self.embers: list[_EndingEmber] = []
        self.reset()

    def reset(self) -> None:
        self.scene_index = 0
        self.prev_scene_index = None
        self.scene_elapsed = 0.0
        self.total_elapsed = 0.0
        self.reveal_all = False
        self.last_char_count = 0
        self.epilogue_mode = False
        self.epilogue_elapsed = 0.0
        palette = ENDING_SCENES[0][3]
        self.embers = [_EndingEmber(palette, random_y=True) for _ in range(38)]

    def update(self, delta_time: float) -> bool:
        """Advance animation/typewriter. Returns True when a subtle text-tick sound should play."""
        if delta_time <= 0.0:
            return False
        self.scene_elapsed += delta_time
        self.total_elapsed += delta_time
        if self.epilogue_mode:
            self.epilogue_elapsed += delta_time

        palette = ENDING_SCENES[self.scene_index][3]
        for ember in self.embers:
            ember.x += (ember.vx + sin(self.total_elapsed * 1.4 + ember.phase) * 14.0) * delta_time
            ember.y += ember.vy * delta_time
            if ember.y > SCREEN_HEIGHT - 50.0 or ember.x < -20.0 or ember.x > SCREEN_WIDTH + 20.0:
                ember.__init__(palette, random_y=False)

        if self.epilogue_mode or self.reveal_all:
            return False
        _, lines, _, _ = ENDING_SCENES[self.scene_index]
        full_text = "".join(lines)
        shown = min(len(full_text), int(self.scene_elapsed * ENDING_TYPE_SPEED))
        if shown - self.last_char_count >= 2:
            self.last_char_count = shown
            return full_text[shown - 1] != " "
        return False

    def advance(self) -> str:
        """Advance text/scene. Returns 'reveal', 'next', 'epilogue', or 'done'."""
        if self.epilogue_mode:
            if self.epilogue_elapsed >= 0.6:
                return "done"
            return "reveal"

        _, lines, _, _ = ENDING_SCENES[self.scene_index]
        total_chars = sum(len(line) for line in lines)
        if not self.reveal_all and int(self.scene_elapsed * ENDING_TYPE_SPEED) < total_chars:
            self.reveal_all = True
            self.last_char_count = total_chars
            return "reveal"

        if self.scene_index + 1 < len(ENDING_SCENES):
            self.prev_scene_index = self.scene_index
            self.scene_index += 1
            self.scene_elapsed = 0.0
            self.reveal_all = False
            self.last_char_count = 0
            return "next"

        self.epilogue_mode = True
        self.epilogue_elapsed = 0.0
        return "epilogue"

    def _draw_scene_art(self, index: int, elapsed: float, opacity: float) -> None:
        img = self.images[index]
        if img is None or opacity <= 0.01:
            return
        _, _, (z0, z1, px0, px1, py0, py1), _ = ENDING_SCENES[index]
        t = min(1.0, elapsed / 12.0)
        # 부드러운 ease-out 켄 번즈 카메라 이동
        ease = 1.0 - (1.0 - t) * (1.0 - t)
        zoom = z0 + (z1 - z0) * ease
        pan_x = px0 + (px1 - px0) * ease
        pan_y = py0 + (py1 - py0) * ease

        # 16:9 비율 유지하며 화면을 가득 채우도록 스케일 계산
        base_scale = max(SCREEN_WIDTH / max(1, img.w), SCREEN_HEIGHT / max(1, img.h))
        draw_w = img.w * base_scale * zoom
        draw_h = img.h * base_scale * zoom
        img.opacify(max(0.0, min(1.0, opacity)))
        img.draw(SCREEN_WIDTH / 2 + pan_x, SCREEN_HEIGHT / 2 + pan_y, draw_w, draw_h)
        img.opacify(1.0)

    def draw(
        self,
        title_font,
        heading_font,
        menu_font,
        hint_font,
        draw_centered_text: Callable,
        cleared_count: int,
        best_cellar_score: int,
        best_mirror_moves: int | None,
    ) -> None:
        pico2d.clear_canvas()
        _fill(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (8, 10, 18))

        # 1) 고화질 배경 일러스트 + 크로스페이드
        fade_in = min(1.0, self.scene_elapsed / ENDING_CROSSFADE)
        if self.prev_scene_index is not None and fade_in < 1.0:
            self._draw_scene_art(self.prev_scene_index, 12.0, 1.0)
            self._draw_scene_art(self.scene_index, self.scene_elapsed, fade_in)
        else:
            self._draw_scene_art(self.scene_index, self.scene_elapsed, fade_in if self.prev_scene_index is None else 1.0)

        # 장면 전환 순간 은은한 황금빛 플레어
        if self.prev_scene_index is not None and self.scene_elapsed < 0.55:
            bloom_a = int(85 * (1.0 - self.scene_elapsed / 0.55))
            _fill(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (255, 232, 178, bloom_a))

        # 2) 3색 기억 불꽃 & 빛가루 파티클
        for ember in self.embers:
            twinkle = 0.55 + 0.45 * sin(self.total_elapsed * 4.2 + ember.phase)
            alpha = int(165 * twinkle)
            draw_circle(ember.x, ember.y, int(ember.size * 2.2), *ember.color, int(alpha * 0.28), filled=True)
            draw_circle(ember.x, ember.y, int(ember.size), *ember.color, alpha, filled=True)

        # 3) 상·하단 시네마틱 레터박스
        _fill(0, SCREEN_HEIGHT - 66, SCREEN_WIDTH, 66, (8, 10, 16, 236))
        draw_line(0, SCREEN_HEIGHT - 66, SCREEN_WIDTH, SCREEN_HEIGHT - 66, 188, 154, 96, 175)

        if not self.epilogue_mode:
            title, lines, _, _ = ENDING_SCENES[self.scene_index]
            draw_centered_text(hint_font, f"TRUE ENDING   ·   {title}", SCREEN_WIDTH / 2, SCREEN_HEIGHT - 33, (240, 214, 154))

            # 하단 자막 레터박스
            _fill(0, 0, SCREEN_WIDTH, 188, (8, 10, 18, 228))
            draw_line(0, 188, SCREEN_WIDTH, 188, 188, 154, 96, 190)
            draw_line(0, 184, SCREEN_WIDTH, 184, 88, 118, 128, 110)

            full_chars = sum(len(line) for line in lines)
            shown = full_chars if self.reveal_all else min(full_chars, int(self.scene_elapsed * ENDING_TYPE_SPEED))
            rem = shown
            for row, line in enumerate(lines):
                part = line[:rem]
                rem = max(0, rem - len(line))
                y = 134 - row * 40
                draw_centered_text(menu_font, part, SCREEN_WIDTH / 2 + 2, y - 2, (4, 6, 12))
                draw_centered_text(menu_font, part, SCREEN_WIDTH / 2, y, (246, 236, 214))

            # 장면 진행 별표 & 다음 안내
            dot_gap = 28
            start_x = SCREEN_WIDTH / 2 - (len(ENDING_SCENES) - 1) * dot_gap / 2
            for idx in range(len(ENDING_SCENES)):
                dx = start_x + idx * dot_gap
                if idx == self.scene_index:
                    draw_circle(dx, 56, 6, 246, 208, 122, filled=True)
                elif idx < self.scene_index:
                    draw_circle(dx, 56, 5, 118, 216, 222, filled=True)
                else:
                    draw_circle(dx, 56, 5, 86, 102, 118)

            done_typing = shown >= full_chars
            pulse = 0.5 + 0.5 * sin(self.total_elapsed * 4.5)
            prompt = "ENTER / SPACE / 클릭  다음 장면     ·     ESC  로비로" if done_typing else "ENTER / SPACE / 클릭  전체 보기     ·     ESC  건너뛰기"
            p_col = (232, 210, 156) if done_typing else (142, 166, 178)
            if done_typing:
                p_col = (int(190 + 52 * pulse), int(172 + 44 * pulse), int(122 + 34 * pulse))
            draw_centered_text(hint_font, prompt, SCREEN_WIDTH / 2, 24, p_col)
        else:
            # 4) 감동적인 최종 에필로그 & 클리어 크레딧 카드
            epi_alpha = min(1.0, self.epilogue_elapsed / 0.85)
            _fill(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (8, 10, 18, int(135 * epi_alpha)))
            _fill(0, 0, SCREEN_WIDTH, 66, (8, 10, 16, 236))
            draw_line(0, 66, SCREEN_WIDTH, 66, 188, 154, 96, 175)
            draw_centered_text(hint_font, "TRUE ENDING   ·   FIN", SCREEN_WIDTH / 2, SCREEN_HEIGHT - 33, (246, 216, 146))

            px, py, pw, ph = 260, 210, 1080, 470
            _fill(px, py, pw, ph, (14, 18, 30, int(226 * epi_alpha)))
            draw_rectangle(px, py, px + pw, py + ph, 224, 188, 114, int(235 * epi_alpha), filled=False)
            draw_rectangle(px + 10, py + 10, px + pw - 10, py + ph - 10, 104, 154, 166, int(175 * epi_alpha), filled=False)

            if epi_alpha > 0.25:
                draw_centered_text(hint_font, "★   T R U E   E N D I N G   ★", SCREEN_WIDTH / 2, 620, (128, 228, 230))
                draw_centered_text(title_font, "Avoid My Past", SCREEN_WIDTH / 2 + 3, 536, (6, 10, 18))
                draw_centered_text(title_font, "Avoid My Past", SCREEN_WIDTH / 2, 540, (246, 222, 168))
                draw_line(490, 488, 1110, 488, 188, 154, 96, 190)
                draw_centered_text(
                    menu_font,
                    "\"과거에서 도망치던 아이는, 이제 내일을 향해 걷는다.\"",
                    SCREEN_WIDTH / 2, 434, (244, 234, 212),
                )

                stats = [f"기억 보석  {cleared_count}/3 복원"]
                if best_cellar_score > 0:
                    stats.append(f"지하 저장고 최고 {best_cellar_score}점")
                if best_mirror_moves is not None:
                    stats.append(f"거울의 회랑 최소 {best_mirror_moves}수")
                draw_centered_text(hint_font, "   ·   ".join(stats), SCREEN_WIDTH / 2, 356, (238, 208, 134))
                draw_centered_text(hint_font, "플레이해 주셔서 감사합니다!   —   제작: 장현진", SCREEN_WIDTH / 2, 298, (186, 204, 214))

            draw_centered_text(
                hint_font,
                "ENTER / SPACE / 클릭  시간의 홀로 돌아가기     ·     ESC  타이틀 메뉴",
                SCREEN_WIDTH / 2, 33, (226, 212, 174),
            )
