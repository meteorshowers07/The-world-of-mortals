# -*- coding: utf-8 -*-
"""
宇宙之心 · 3D 光点爱心 (Cosmic Heart 3D)

基于 pygame-ce 的高密度粒子动画。之前的 turtle 版本在几千粒子时
只有 ~10 FPS，本版可稳定 60 FPS：
  * 一颗几乎撑满整个窗口的三维立体爱心，
    整颗心由约 3600 粒极小的发光光点"全部填充"铺满（不只是边缘）：
    - 3D 模型 = 2D 心形轮廓 + 靠垫式厚度（边缘薄、中心凸起）
    - 88% 光点按面积均匀填充整颗心的体积，
      12% 光点沿心形边界形成稍亮的剪影轮廓
    - 每粒光点核心仅 1-2 像素（外带 5 像素柔光晕），
      密度高，像最细腻的粉色光尘
    - 爱心绕 Y 轴轻轻摆动（约 ±18°），心形始终正对观众
    - 透视投影：近大远小；深度着色：近亮远暗、近处泛白光
    - 随心跳整体缩放，每粒光点独立闪烁
  * 深邃星空背景：深空渐变 + 蓝紫星云雾霭 + 斜向银河星尘带 +
    四层深浅不一的星野 + 带十字光芒的亮星 + 闪烁亮星
  * 时不时划过的流星（带渐变尾巴）
  * "I LOVE YOU" 位于爱心正中央，带粉色光晕

依赖（只需安装一次）：
    .venv/bin/pip install pygame-ce

运行方式：
    .venv/bin/python pink_heart.py
    （PyCharm 里选择 .venv 解释器直接运行即可）

按 Esc 或关闭窗口退出。
"""

import math
import os
import random
import sys
import time

try:
    import pygame
except ImportError:
    print("缺少 pygame-ce，请先运行：.venv/bin/pip install pygame-ce")
    sys.exit(1)

# ---------- 常量 ----------
W, H = 860, 700                    # 窗口尺寸
BG = (7, 8, 26)                    # 深邃宇宙背景色（近黑的深蓝）
WHITE = (255, 255, 255)

# 星云雾霭色调（蓝紫系暗色，不含粉色，营造太空纵深）
NEBULA_HUES = [
    (20, 16, 52),
    (26, 20, 62),
    (16, 24, 60),
    (30, 16, 48),
    (12, 22, 50),
]

# 星野色调（白、蓝白、暖黄、极淡粉）
STAR_TINTS = [
    (210, 215, 240),
    (255, 255, 255),
    (255, 236, 200),
    (200, 225, 255),
    (255, 215, 225),
]

# 闪烁亮星颜色（白、金黄、粉、淡蓝）
STAR_COLORS = [
    (255, 255, 255),
    (255, 223, 150),
    (255, 182, 193),
    (173, 216, 230),
]

# 剪影轮廓：比填充光点更亮，勾勒出清晰的心形边界
SILHOUETTE_COLORS = (
    [(255, 240, 248)] * 4
    + [(255, 255, 255)] * 3
    + [(255, 205, 222)] * 3
)

# 均匀填充的光点调色板（粉色系，偶有亮点）
INNER_COLORS = (
    [(255, 105, 180)] * 4
    + [(255, 92, 168)] * 3
    + [(255, 130, 170)] * 3
    + [(255, 150, 185)] * 2
    + [(255, 220, 235)]
)

# 3D 参数
SCALE = 17.5        # 心形单位 -> 屏幕像素（爱心几乎撑满窗口）
FOCAL = 20.0        # 透视焦距（越大透视越弱）
ZMAX = 3.0          # 爱心最大厚度（心形单位）
TILT = 0.16         # 基础俯视角（弧度）
SWAY = 0.32         # 绕 Y 轴摆动幅度（弧度，约 ±18°，幅度较小）
NUM = 3600          # 组成爱心的光点总数（想要更密可继续加大）
CENTER_Y = 35.0     # 爱心在窗口中的垂直偏移
HEART_CY = CENTER_Y - 43.75   # 爱心几何中心的屏幕 y 坐标（≈ -9）
TEXT_Y = HEART_CY - 9         # "I LOVE YOU" 文字位置

N_BUCKETS = 5       # 光点亮度分级数
SPRITE_SIZE = 5     # 光点精灵尺寸（像素，含柔光晕）

# 统一调色板：把颜色映射到索引，粒子只存索引
PALETTE = []
PALETTE_INDEX = {}


def _ci(color):
    """颜色 -> 调色板索引。"""
    if color not in PALETTE_INDEX:
        PALETTE_INDEX[color] = len(PALETTE)
        PALETTE.append(color)
    return PALETTE_INDEX[color]


def heart_point(t):
    """经典心形曲线的参数方程（t 为弧度）。

    x = 16 * sin(t)^3
    y = 13*cos(t) - 5*cos(2t) - 2*cos(3t) - cos(4t)
    """
    x = 16 * math.sin(t) ** 3
    y = (
        13 * math.cos(t)
        - 5 * math.cos(2 * t)
        - 2 * math.cos(3 * t)
        - math.cos(4 * t)
    )
    return x, y


def make_particles(num):
    """生成组成 3D 爱心的光点模型数据。

    88% 光点按面积均匀填充（r = sqrt(u)），z 轴完整填满体积；
    12% 光点落在心形边界上，形成一圈更亮的剪影轮廓。
    """
    particles = []
    for _ in range(num):
        ang = random.uniform(0, 2 * math.pi)
        hx, hy = heart_point(ang)
        if random.random() < 0.12:
            # 剪影轮廓环：贴着边界、z=0，稍亮，保证心形一眼可辨
            r = random.uniform(0.965, 1.0)
            jit = 0.015
            pz = 0.0
            kind = 0
            color = random.choice(SILHOUETTE_COLORS)
        else:
            # 面积均匀填充 + 完整体积厚度（边缘薄、中心凸起）
            r = math.sqrt(random.random())
            jit = 0.05
            thick = math.sqrt(max(0.0, 1 - r * r))
            pz = random.uniform(-1, 1) * thick * ZMAX
            kind = 1
            color = random.choice(INNER_COLORS)
        particles.append({
            "px": hx * r + random.uniform(-jit, jit),
            "py": hy * r + random.uniform(-jit, jit),
            "pz": pz,
            "ci": _ci(color),
            "kind": kind,
            "speed": random.uniform(0.04, 0.18),
            "phase": random.uniform(0, 2 * math.pi),
        })
    return particles


def make_glow(color, lv):
    """预渲染一粒"柔光晕 + 亮核心"的光点精灵。

    亮度级别 lv 决定颜色亮度与透明度：级别越高越亮、越不透明。
    """
    t = (lv + 1) / N_BUCKETS
    r = BG[0] + (color[0] - BG[0]) * t
    g = BG[1] + (color[1] - BG[1]) * t
    b = BG[2] + (color[2] - BG[2]) * t
    a_max = 255 * t
    surf = pygame.Surface((SPRITE_SIZE, SPRITE_SIZE), pygame.SRCALPHA)
    c = (SPRITE_SIZE - 1) / 2
    for i in range(SPRITE_SIZE):
        for j in range(SPRITE_SIZE):
            dd = math.hypot(i - c, j - c)
            if dd <= c:
                a = int(a_max * (1.0 - dd / c) ** 1.6)
                surf.set_at((i, j), (int(r), int(g), int(b), a))
    return surf


def main():
    pygame.init()
    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption("宇宙之心 · 3D 光点爱心")
    clock = pygame.time.Clock()
    bench = os.environ.get("PINK_HEART_BENCH") == "1"

    # ---------- 1. 光点精灵（预渲染：调色板 × 亮度级别） ----------
    heart_particles = make_particles(NUM)
    sprites = {}
    for ci, c in enumerate(PALETTE):
        for lv in range(N_BUCKETS):
            sprites[(ci, lv)] = make_glow(c, lv)

    # ---------- 2. 深邃星空背景（静态，只画一次） ----------
    bg = pygame.Surface((W, H))

    def _lerp(c1, c2, t):
        return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))

    # 2.1 深空渐变：顶部微亮偏蓝紫，底部沉入近黑，营造空间纵深
    top_c, mid_c, bot_c = (11, 12, 34), (6, 7, 22), (2, 2, 10)
    for y in range(H):
        if y < H * 0.45:
            c = _lerp(top_c, mid_c, y / (H * 0.45))
        else:
            c = _lerp(mid_c, bot_c, (y - H * 0.45) / (H * 0.55))
        pygame.draw.line(bg, c, (0, y), (W, y))

    # 2.2 蓝紫星云雾霭：许多小圆斑拼成的不规则雾团（不是大圆片）
    nebula = pygame.Surface((W, H), pygame.SRCALPHA)
    for _ in range(7):
        cx = random.randint(-430, 430)
        cy = random.randint(-350, 350)
        base = random.choice(NEBULA_HUES)
        for _ in range(26):
            ox = random.gauss(0, 55)
            oy = random.gauss(0, 40)
            rad = random.randint(10, 48)
            a = random.randint(4, 11)
            pygame.draw.circle(nebula, (*base, a),
                               (int(W // 2 + cx + ox), int(H // 2 - cy - oy)),
                               rad)
    bg.blit(nebula, (0, 0))

    # 2.3 斜向银河星尘带：约 900 粒细小星尘沿对角线散布（细密、非实心条带）
    milky = pygame.Surface((W, H), pygame.SRCALPHA)
    for _ in range(900):
        u = random.uniform(0, 1)
        bx = -440 + 880 * u
        by = -360 + 720 * u + random.gauss(0, 52)
        c = random.choice([(150, 160, 210), (190, 195, 230),
                           (215, 215, 240), (170, 175, 215)])
        a = random.randint(26, 110)
        pygame.draw.circle(milky, (*c, a),
                           (int(W // 2 + bx), int(H // 2 - by)),
                           random.randint(1, 2))
    bg.blit(milky, (0, 0))

    # 2.4 四层星野：远景 → 中景 → 近景 → 带十字光芒的亮星
    stars_layer = pygame.Surface((W, H), pygame.SRCALPHA)
    for _ in range(420):            # 远景：细密暗星
        pygame.draw.circle(stars_layer,
                           (*random.choice(STAR_TINTS), random.randint(60, 120)),
                           (random.randint(0, W - 1), random.randint(0, H - 1)),
                           1)
    for _ in range(260):            # 中景：稍亮、稍大
        pygame.draw.circle(stars_layer,
                           (*random.choice(STAR_TINTS), random.randint(130, 210)),
                           (random.randint(0, W - 1), random.randint(0, H - 1)),
                           random.randint(1, 2))
    for _ in range(70):             # 近景：明亮
        pygame.draw.circle(stars_layer,
                           (*random.choice(STAR_TINTS), random.randint(200, 255)),
                           (random.randint(0, W - 1), random.randint(0, H - 1)),
                           2)
    for _ in range(26):             # 亮星 + 细十字光芒
        x = random.randint(20, W - 21)
        y = random.randint(20, H - 21)
        c = random.choice(STAR_TINTS)
        pygame.draw.circle(stars_layer, (*c, 255), (x, y), 2)
        L = random.randint(5, 8)
        pygame.draw.line(stars_layer, (*c, 130), (x - L, y), (x + L, y), 1)
        pygame.draw.line(stars_layer, (*c, 130), (x, y - L), (x, y + L), 1)
    bg.blit(stars_layer, (0, 0))

    # ---------- 3. 闪烁亮星 ----------
    stars = []
    for _ in range(60):
        stars.append({
            "pos": (random.randint(0, W - 1), random.randint(0, H - 1)),
            "color": random.choice(STAR_COLORS),
            "size": random.uniform(0.6, 1.6),
            "speed": random.uniform(0.03, 0.12),
            "phase": random.uniform(0, 2 * math.pi),
        })

    # ---------- 4. 流星（画在独立透明层上） ----------
    meteor_layer = pygame.Surface((W, H), pygame.SRCALPHA)
    meteor_state = {
        "active": False,
        "delay": random.randint(60, 180),
        "x": 0.0, "y": 0.0,
        "dx": 0.0, "dy": 0.0,
        "trail": [],
    }

    def spawn_meteor():
        """随机在右上方生成一颗向左下方飞行的流星。"""
        m = meteor_state
        m["active"] = True
        m["x"] = random.uniform(60, 440)
        m["y"] = random.uniform(100, 330)
        speed = random.uniform(9, 15)
        ang = math.radians(random.uniform(200, 235))
        m["dx"] = speed * math.cos(ang)
        m["dy"] = speed * math.sin(ang)
        m["trail"] = []

    def update_meteor():
        """移动流星并绘制渐变尾巴；飞出窗口后重新等待。"""
        m = meteor_state
        meteor_layer.fill((0, 0, 0, 0))
        if not m["active"]:
            m["delay"] -= 1
            if m["delay"] <= 0:
                spawn_meteor()
            return
        m["x"] += m["dx"]
        m["y"] += m["dy"]
        m["trail"].append((m["x"], m["y"]))
        if len(m["trail"]) > 28:
            m["trail"].pop(0)
        n = len(m["trail"])
        for i in range(n - 1):
            k = (i + 1) / n                       # 尾巴由暗到亮渐变
            c = (int(230 * k), int(190 * k), int(240 * k), int(180 * k))
            p1 = (W // 2 + int(m["trail"][i][0]),
                  H // 2 - int(m["trail"][i][1]))
            p2 = (W // 2 + int(m["trail"][i + 1][0]),
                  H // 2 - int(m["trail"][i + 1][1]))
            pygame.draw.line(meteor_layer, c, p1, p2, 2)
        pygame.draw.circle(meteor_layer, (255, 255, 255, 255),
                           (W // 2 + int(m["x"]), H // 2 - int(m["y"])), 3)
        if m["x"] < -460 or m["y"] < -380 or m["x"] > 460:
            m["active"] = False
            m["delay"] = random.randint(90, 280)

    # ---------- 5. 文字 ----------
    fonts = {}

    def get_font(size):
        f = fonts.get(size)
        if f is None:
            f = pygame.font.SysFont("arial", size, bold=True)
            fonts[size] = f
        return f

    def draw_text(pulse):
        """在爱心正中央绘制带光晕的 "I LOVE YOU"（每帧最后画，保证最上层）。"""
        fs = int(26 * (1 + 0.04 * pulse))
        font = get_font(fs)
        glow_surf = font.render("I LOVE YOU", True, (122, 43, 82))
        main_surf = font.render("I LOVE YOU", True, (255, 217, 232))
        cx, cy = W // 2, H // 2 + int(-TEXT_Y)
        for dx, dy in [(-2, 0), (2, 0), (0, -2), (0, 2),
                       (-1, -1), (1, -1), (-1, 1), (1, 1)]:
            screen.blit(glow_surf, glow_surf.get_rect(center=(cx + dx, cy + dy)))
        screen.blit(main_surf, main_surf.get_rect(center=(cx, cy)))

    # ---------- 主循环 ----------
    frame = 0
    t0 = time.time()
    running = True
    while running:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                running = False

        pulse = math.sin(frame * 0.15)     # 心跳节奏
        beat = 1 + 0.05 * pulse            # 爱心整体缩放
        rot_y = SWAY * math.sin(frame * 0.012)
        tilt_x = TILT + 0.05 * math.sin(frame * 0.007)
        sin_y, cos_y = math.sin(rot_y), math.cos(rot_y)
        sin_x, cos_x = math.sin(tilt_x), math.cos(tilt_x)

        screen.blit(bg, (0, 0))

        # 星星闪烁
        for s in stars:
            b = 0.5 + 0.5 * math.sin(frame * s["speed"] + s["phase"])
            glow = 0.25 + 0.75 * b
            c = tuple(BG[i] + (s["color"][i] - BG[i]) * glow for i in range(3))
            pygame.draw.circle(screen, c, s["pos"],
                               max(1, int(s["size"] * (0.5 + 1.2 * b))))

        # 3D 爱心光点：旋转 -> 透视投影 -> 深度着色 -> 选亮度精灵
        X, Y = W // 2, H // 2
        for p in heart_particles:
            # 1) 绕 Y 轴旋转
            x1 = p["px"] * cos_y + p["pz"] * sin_y
            z1 = -p["px"] * sin_y + p["pz"] * cos_y
            # 2) 绕 X 轴俯仰
            y1 = p["py"] * cos_x - z1 * sin_x
            z2 = p["py"] * sin_x + z1 * cos_x     # 正 = 靠近观众
            # 3) 透视投影（近大远小）
            persp = FOCAL / (FOCAL - z2)
            sx = x1 * persp * SCALE * beat
            sy = y1 * persp * SCALE * beat + CENTER_Y

            # 4) 深度着色：近亮远暗；剪影轮廓更亮；近处泛白光
            d = min(1.0, max(0.0, (z2 + 4.5) / 9.0))
            b = 0.5 + 0.5 * math.sin(frame * p["speed"] + p["phase"])
            if p["kind"] == 0:
                br = (0.88 + 0.12 * b) * (0.80 + 0.20 * d)
            else:
                br = (0.62 + 0.22 * b) * (0.50 + 0.50 * d)
            if d > 0.75:
                hl = (d - 0.75) * 1.8
                br = br + (1.0 - br) * hl * 0.5
            lv = min(N_BUCKETS - 1, int(br * N_BUCKETS))
            screen.blit(sprites[(p["ci"], lv)],
                        (X + int(sx) - 2, Y - int(sy) - 2))

        # 流星（文字之前，文字保持最上层）
        update_meteor()
        screen.blit(meteor_layer, (0, 0))

        # 文字（最后画 → 最上层）
        draw_text(pulse)

        pygame.display.flip()
        frame += 1
        if bench and frame >= 150:
            print("FPS: %.1f" % (150 / (time.time() - t0)))
            running = False
        clock.tick(60)

    pygame.quit()


if __name__ == "__main__":
    main()
