"""
MobilityCoins - Video 2: Credits per trip  +  Where the TTI comes from

Render a scene:
    manim -pqh credits_tti.py CreditCostFunctions
    manim -pqh credits_tti.py CreditsPerTrip
    manim -pqh credits_tti.py CongestionTTI
(use -pql for a quick low-quality preview, add -t for a transparent .mov)
"""

import math
from manim import *

# --------------------------------------------------------------------------
# Settings (same look as the other videos)
# --------------------------------------------------------------------------
LIGHT_THEME = True

BG = WHITE if LIGHT_THEME else "#0f1117"
FG = BLACK if LIGHT_THEME else WHITE
MUTED = GREY_D if LIGHT_THEME else GREY_B
config.background_color = BG

C_CAR = TEAL_D if LIGHT_THEME else TEAL_B
C_BASE = BLUE_D if LIGHT_THEME else BLUE_B
C_DELTA = GREEN_D if LIGHT_THEME else GREEN_B
C_DIST = DARK_BROWN if LIGHT_THEME else LIGHT_BROWN
C_SUM = GREY_BROWN
C_PRICE = RED_D if LIGHT_THEME else RED_B
C_LEN = PURPLE_D if LIGHT_THEME else PINK
C_PT = GOLD_E if LIGHT_THEME else YELLOW
C_BIKE = GREEN_D if LIGHT_THEME else GREEN_B
C_TTI = RED_D if LIGHT_THEME else RED_B
C_MEAN = BLUE_D if LIGHT_THEME else BLUE_B
C_FREE = GREEN_D if LIGHT_THEME else GREEN_B
C_SIGMA = PURPLE_D if LIGHT_THEME else PINK
C_K = TEAL_D if LIGHT_THEME else TEAL_B
C_MEAS = ORANGE

HOLD = 2.2  # seconds each term stays highlighted


# --------------------------------------------------------------------------
# Shared helpers
# --------------------------------------------------------------------------
class LegendScene(Scene):
    def build_legend(self, entries, top):
        """entries: list of (symbol_tex, meaning, value, color)."""
        rows = VGroup()
        for i, (sym, meaning, value, col) in enumerate(entries):
            y = top - i * 0.62
            s = MathTex(sym, font_size=38, color=col).move_to([0, y, 0])
            m = Text(meaning, font_size=25, color=FG).move_to([0, y, 0])
            v = (Text(value, font_size=25, color=col) if value
                 else VectorizedPoint()).move_to([0, y, 0])
            rows.add(VGroup(s, m, v))
        sym_w = max(r[0].width for r in rows)
        mean_w = max(r[1].width for r in rows)
        for r in rows:
            r[0].set_x(sym_w / 2)
            r[1].set_x(sym_w + 0.45, direction=LEFT)
            r[2].set_x(sym_w + 0.45 + mean_w + 0.8, direction=LEFT)
        rows.set_x(0)
        box = SurroundingRectangle(rows, buff=0.3, corner_radius=0.15,
                                   color=MUTED, stroke_width=1.5)
        return rows, box

    def walk_terms(self, targets, rows, *, dim_previous=True):
        """targets[i] = (mobject or list of mobjects, color), shown with legend row i."""
        highlight = None
        for i, (target, col) in enumerate(targets):
            parts = target if isinstance(target, list) else [target]
            new_box = VGroup(*[SurroundingRectangle(p, color=col, buff=0.1,
                                                    corner_radius=0.08) for p in parts])
            anims = [p.animate.set_color(col) for p in parts]
            anims.append(FadeIn(rows[i], shift=0.25 * RIGHT))
            anims.append(Create(new_box) if highlight is None
                         else ReplacementTransform(highlight, new_box))
            if dim_previous and i > 0:
                anims.append(rows[i - 1].animate.set_opacity(0.45))
            self.play(*anims, run_time=1.0)
            self.wait(HOLD)
            highlight = new_box
        self.play(FadeOut(highlight), rows.animate.set_opacity(1.0), run_time=0.6)
        self.wait(1.2)


def fraction(num, den, font_size):
    n = MathTex(*num, font_size=font_size, color=FG)
    d = MathTex(*den, font_size=font_size, color=FG)
    bar = Line(LEFT, RIGHT, color=FG, stroke_width=3)
    bar.set_width(max(n.width, d.width) + 0.25)
    return VGroup(n, bar, d).arrange(DOWN, buff=0.14)


def bullet(tex, col, font_size=38):
    d = Dot(radius=0.07, color=col)
    t = Tex(tex, font_size=font_size, color=FG)
    return VGroup(d, t).arrange(RIGHT, buff=0.25)


def show_car_formula(scene, colors=(C_CAR, C_BASE, C_DELTA, C_DIST, C_SUM, C_PRICE, C_LEN),
                     *, dim_previous=True):
    eq = MathTex(
        r"c_{\text{car}}", r"=", r"c_0", r"+", r"\delta", r"\cdot",
        r"\ln(1 + d_{\text{km}})", r"+", r"\sum_{l \in \text{route}}",
        r"p(\text{TTI}_l)", r"\cdot", r"L_l",
        font_size=56, color=FG,
    ).move_to(UP * 2.4)
    car, _, base, _, factor, _, distance, _, route, price, _, length = eq
    terms = [
        (car, r"c_{\text{car}}", "Credits of a car trip", ""),
        (base, r"c_0", "Base charge per trip", "1.0"),
        (factor, r"\delta", "Distance factor", "2.0"),
        (distance, r"\ln(1+d)", "Distance driven, damped", "d in km"),
        (route, r"\textstyle\sum_l", "All links of the route", ""),
        (price, r"p(\text{TTI}_l)", "Congestion price per km", "0 / 0.5 / 1.0"),
        (length, r"L_l", "Link length", "km"),
    ]

    scene.play(Write(eq), run_time=2)
    scene.wait(0.8)
    rows, box = scene.build_legend([
        (symbol, meaning, value, color)
        for (_, symbol, meaning, value), color in zip(terms, colors)
    ], top=0.85)
    scene.play(Create(box), run_time=0.6)
    scene.walk_terms([(term[0], color) for term, color in zip(terms, colors)],
                     rows, dim_previous=dim_previous)
    return eq, rows, box


class CreditCostFunctions(LegendScene):
    def construct(self):
        car_blue = "#005CB8" if LIGHT_THEME else "#75BFFF"
        orange = "#BB4900" if LIGHT_THEME else "#FFAB63"
        green = "#11743C" if LIGHT_THEME else "#73DC84"
        teal = "#007784" if LIGHT_THEME else "#6CE2E8"
        magenta = "#AA1C79" if LIGHT_THEME else "#FF80CD"
        red = "#BC2537" if LIGHT_THEME else "#FF8F9A"
        purple = "#6638AC" if LIGHT_THEME else "#C5A3FF"
        colors = (car_blue, orange, green, teal, magenta, red, purple)
        eq, rows, box = show_car_formula(self, colors, dim_previous=False)

        car_terms = list(eq.tex_strings)
        car_terms[2] = "1"
        car_terms[4] = "2"
        car = MathTex(*car_terms, font_size=56, color=FG).move_to(eq)
        for index, color in zip((0, 2, 4, 6, 8, 9, 11), colors):
            car[index].set_color(color)
        self.play(FadeOut(rows, shift=0.25 * DOWN), FadeOut(box), run_time=0.8)
        self.play(TransformMatchingTex(eq, car), run_time=0.8)

        pt = MathTex(
            r"c_{\text{PT}}", r"=",
            r"\begin{cases}0.75 & \text{peak departure}\\"
            r"0.50 & \text{off-peak departure}\end{cases}",
            font_size=48, color=FG,
        ).move_to(UP * 0.75)
        bike = MathTex(r"c_{\text{bike}}", r"=", r"0.10", font_size=48, color=FG).move_to(DOWN * 1.15)
        walk = MathTex(r"c_{\text{walk}}", r"=", r"0", font_size=48, color=FG).move_to(DOWN * 2.25)
        for formula, color in [(pt, magenta), (bike, green), (walk, orange)]:
            formula[0].set_color(color)
            formula.shift((car[1].get_x() - formula[1].get_x()) * RIGHT)

        peak_hours = Text("Peak hours 07:00–09:00 and 16:00–19:00", font_size=22, color=FG)
        peak_hours.next_to(pt[2], DOWN, buff=0.18).align_to(pt[2], LEFT)
        self.play(Write(pt), FadeIn(peak_hours), run_time=1.3)
        self.wait(1.2)
        self.play(Write(bike), run_time=0.8)
        self.wait(0.6)
        self.play(Write(walk), run_time=0.8)
        self.wait(3)


# ==========================================================================
# Scene 1: credits per trip
# ==========================================================================
class CreditsPerTrip(LegendScene):
    def construct(self):
        # ------------------------------------------------------------------
        # 1) Car formula, term by term
        # ------------------------------------------------------------------
        eq, rows, box = show_car_formula(self)
        self.play(FadeOut(rows), FadeOut(box))

        # ------------------------------------------------------------------
        # 2) Congestion price p(TTI) as a step function
        # ------------------------------------------------------------------
        axes = Axes(
            x_range=[1, 3, 0.5], y_range=[0, 1.2, 0.5],
            x_length=7.0, y_length=3.0, tips=False,
            axis_config={"color": FG, "stroke_width": 2},
        ).move_to(DOWN * 1.55)
        x_lab = MathTex(r"\text{TTI}", font_size=34, color=FG).next_to(axes.x_axis, RIGHT, buff=0.2)
        y_lab = Text("credits per km", font_size=22, color=FG).rotate(PI / 2)
        y_lab.next_to(axes.y_axis, LEFT, buff=0.75)
        x_ticks = VGroup(*[
            MathTex(t, font_size=28, color=FG).next_to(axes.c2p(v, 0), DOWN, buff=0.15)
            for t, v in [("1", 1), ("1.5", 1.5), ("2", 2), ("3", 3)]])
        y_ticks = VGroup(*[
            MathTex(t, font_size=28, color=FG).next_to(axes.c2p(1, v), LEFT, buff=0.15)
            for t, v in [("0", 0), ("0.5", 0.5), ("1.0", 1.0)]])

        steps = VGroup(
            Line(axes.c2p(1, 0), axes.c2p(1.5, 0)),
            Line(axes.c2p(1.5, 0.5), axes.c2p(2, 0.5)),
            Line(axes.c2p(2, 1.0), axes.c2p(3, 1.0)),
        ).set_stroke(C_PRICE, width=6)
        guides = VGroup(
            DashedLine(axes.c2p(1.5, 0), axes.c2p(1.5, 1.15), color=MUTED, stroke_width=1.5),
            DashedLine(axes.c2p(2, 0), axes.c2p(2, 1.15), color=MUTED, stroke_width=1.5),
        )
        thetas = VGroup(
            MathTex(r"\theta_{\text{med}}", font_size=30, color=MUTED).next_to(axes.c2p(1.5, 1.15), UP, buff=0.08),
            MathTex(r"\theta_{\text{high}}", font_size=30, color=MUTED).next_to(axes.c2p(2, 1.15), UP, buff=0.08),
        )
        zones = VGroup(
            Text("free", font_size=22, color=C_DELTA).move_to(axes.c2p(1.25, 0.18)),
            Text("medium", font_size=22, color=ORANGE).move_to(axes.c2p(1.75, 0.68)),
            Text("high", font_size=22, color=C_PRICE).move_to(axes.c2p(2.5, 0.82)),
        )
        tti_def = Tex(r"TTI $=$ travel time $/$ free-flow time", font_size=32,
                      color=MUTED).move_to(UP * 1.05)

        self.play(FadeIn(tti_def))
        self.play(Create(axes), FadeIn(x_lab), FadeIn(y_lab), FadeIn(x_ticks), FadeIn(y_ticks))
        self.play(Create(guides), FadeIn(thetas))

        tracker = ValueTracker(1.0)

        def price(x):
            return 0.0 if x < 1.5 else (0.5 if x < 2.0 else 1.0)

        dot = always_redraw(lambda: Dot(
            axes.c2p(tracker.get_value(), price(tracker.get_value())),
            radius=0.1, color=C_PRICE))
        self.add(dot)
        self.play(Create(steps[0]), FadeIn(zones[0]), tracker.animate.set_value(1.5),
                  run_time=1.4, rate_func=linear)
        self.play(Create(steps[1]), FadeIn(zones[1]), tracker.animate.set_value(2.0),
                  run_time=1.4, rate_func=linear)
        self.play(Create(steps[2]), FadeIn(zones[2]), tracker.animate.set_value(3.0),
                  run_time=1.6, rate_func=linear)
        self.wait(2.5)

        plot = VGroup(axes, x_lab, y_lab, x_ticks, y_ticks, steps, guides, thetas, zones, dot, tti_def)
        dot.clear_updaters()

        # ------------------------------------------------------------------
        # 3) Current values
        # ------------------------------------------------------------------
        final = MathTex(
            r"c_{\text{car}}", r"=", r"1", r"+", r"2", r"\cdot",
            r"\ln(1 + d_{\text{km}})", r"+", r"\sum_{l}",
            r"\{0 \mid 0.5 \mid 1.0\}", r"\cdot", r"L_l",
            font_size=56, color=FG,
        ).move_to(UP * 2.4)
        for i, col in [(0, C_CAR), (2, C_BASE), (4, C_DELTA), (6, C_DIST),
                       (8, C_SUM), (9, C_PRICE), (11, C_LEN)]:
            final[i].set_color(col)
        self.play(FadeOut(plot))
        self.play(*[ReplacementTransform(eq[i], final[i]) for i in range(len(eq))],
                  run_time=1.6)
        self.wait(1.5)

        # ------------------------------------------------------------------
        # 4) All modes: example 10 km trip
        # ------------------------------------------------------------------
        car_10 = 1 + 2 * math.log(11)  # 5.80
        scale = 0.8                     # scene units per credit
        x0 = -2.9
        header = Text("Example: 10 km trip", font_size=26, color=MUTED).move_to(UP * 1.05)

        modes = [
            ("Car", car_10, 2.0, C_CAR, "5.8 + congestion"),
            ("Car passenger", car_10, 2.0, C_CAR, "same as car"),
            ("PT", 0.5, 0.25, C_PT, "0.5  |  peak 0.75"),
            ("Bike", 0.1, 0.0, C_BIKE, "0.1"),
            ("Walk", 0.0, 0.0, MUTED, "0"),
        ]
        bars = VGroup()
        for i, (name, base, extra, col, txt) in enumerate(modes):
            y = 0.2 - i * 0.78
            label = Text(name, font_size=27, color=FG)
            label.move_to([x0 - 0.3, y, 0], aligned_edge=RIGHT)
            parts = VGroup()
            end_x = x0
            if base > 0:
                b = Rectangle(width=max(base * scale, 0.04), height=0.44,
                              fill_color=col, fill_opacity=0.9, stroke_width=0)
                b.move_to([x0, y, 0], aligned_edge=LEFT)
                parts.add(b)
                end_x = b.get_right()[0]
            if extra > 0:
                e = Rectangle(width=extra * scale, height=0.44, fill_color=col,
                              fill_opacity=0.25, stroke_color=col, stroke_width=1.5)
                e.move_to([end_x, y, 0], aligned_edge=LEFT)
                parts.add(e)
                end_x = e.get_right()[0]
            value = Text(txt, font_size=24, color=col if col != MUTED else FG)
            value.move_to([end_x + 0.25, y, 0], aligned_edge=LEFT)
            bars.add(VGroup(label, parts, value))

        peak_note = Text("PT peak: 07–09 and 16–19", font_size=22, color=MUTED)
        peak_note.move_to(DOWN * 3.55)

        self.play(FadeIn(header))
        for row in bars:
            label, parts, value = row
            anims = [FadeIn(label)]
            if len(parts):
                anims.append(GrowFromEdge(parts, LEFT))
            self.play(*anims, run_time=0.8)
            self.play(FadeIn(value, shift=0.15 * RIGHT), run_time=0.5)
            self.wait(1.0)
        self.play(FadeIn(peak_note))
        self.wait(3)


# ==========================================================================
# Scene 2: where the TTI comes from
# ==========================================================================
class CongestionTTI(LegendScene):
    def construct(self):
        # ------------------------------------------------------------------
        # 1) TTI definition
        # ------------------------------------------------------------------
        lhs = MathTex(r"\text{TTI}_l", r"=", r"\max", font_size=60, color=FG)
        frac = fraction([r"\bar{t}_l"], [r"t^{\text{free}}_l"], 60)
        one = MathTex(r"1,\ ", font_size=60, color=FG)
        h = frac.height * 1.05
        lpar = MathTex(r"\Big(", font_size=60, color=FG).stretch_to_fit_height(h)
        rpar = MathTex(r"\Big)", font_size=60, color=FG).stretch_to_fit_height(h)
        eq = VGroup(lhs, lpar, one, frac, rpar).arrange(RIGHT, buff=0.12).move_to(UP * 2.3)
        TTI, MEAN, FREE = lhs[0], frac[0], frac[2]

        self.play(Write(eq), run_time=1.8)
        self.wait(0.8)

        rows, box = self.build_legend([
            (r"\text{TTI}_l", "Travel time index of link l", "≥ 1", C_TTI),
            (r"\bar{t}_l", "Mean car travel time", "per 15-min bin", C_MEAN),
            (r"t^{\text{free}}_l", "Free-flow travel time", "length / free speed", C_FREE),
        ], top=0.45)
        self.play(Create(box), run_time=0.6)
        self.walk_terms([(TTI, C_TTI), (MEAN, C_MEAN), (FREE, C_FREE)], rows)

        notes = VGroup(
            bullet(r"Bin counts with $\geq 5$ cars or trucks", C_MEAN, 34),
            bullet(r"Bikes excluded", C_FREE, 34),
        ).arrange(DOWN, aligned_edge=LEFT, buff=0.3).next_to(box, DOWN, buff=0.45)
        for n in notes:
            self.play(FadeIn(n, shift=0.2 * RIGHT), run_time=0.7)
            self.wait(1.2)
        self.wait(1.0)
        self.play(FadeOut(VGroup(eq, rows, box, notes)))

        # ------------------------------------------------------------------
        # 2) Fixed vs dynamic pricing
        # ------------------------------------------------------------------
        fixed_lab = Text("Fixed (B)", font_size=30, weight=BOLD, color=FG)
        fixed_eq = MathTex(r"\text{TTI}", r"=", r"\text{baseline table}",
                           font_size=48, color=FG)
        dyn_lab = Text("Dynamic (C)", font_size=30, weight=BOLD, color=FG)
        dyn_eq = MathTex(
            r"\text{TTI}_{k+1}", r"=", r"(1-\sigma)", r"\cdot", r"\text{TTI}_k",
            r"+", r"\sigma", r"\cdot", r"\text{TTI}^{\text{meas}}_k",
            font_size=48, color=FG,
        )
        fixed_row = VGroup(fixed_lab, fixed_eq).arrange(RIGHT, buff=0.5)
        dyn_row = VGroup(dyn_lab, dyn_eq).arrange(RIGHT, buff=0.5)
        fixed_row.move_to(UP * 3.0)
        dyn_row.move_to(UP * 1.85)
        # left-align both labels
        left_x = min(fixed_row.get_left()[0], dyn_row.get_left()[0])
        fixed_row.set_x(fixed_row.get_x() + left_x - fixed_row.get_left()[0])
        dyn_row.set_x(dyn_row.get_x() + left_x - dyn_row.get_left()[0])

        self.play(FadeIn(fixed_lab), Write(fixed_eq), run_time=1.4)
        self.wait(1.8)
        self.play(FadeIn(dyn_lab), Write(dyn_eq), run_time=1.8)
        self.wait(0.8)

        rows2, box2 = self.build_legend([
            (r"\text{TTI}_k", "TTI used in iteration k", "start: baseline", C_K),
            (r"\text{TTI}^{\text{meas}}_k", "TTI measured in iteration k", "", C_MEAS),
            (r"\sigma", "Smoothing", "0.3", C_SIGMA),
        ], top=0.55)
        self.play(Create(box2), run_time=0.6)
        self.walk_terms([
            (dyn_eq[4], C_K),
            (dyn_eq[8], C_MEAS),
            ([dyn_eq[2][3], dyn_eq[6]], C_SIGMA),
        ], rows2)
        self.play(FadeOut(rows2), FadeOut(box2))

        # ------------------------------------------------------------------
        # 3) Illustration over the iterations
        # ------------------------------------------------------------------
        axes = Axes(
            x_range=[0, 60, 12], y_range=[1, 2.5, 0.5],
            x_length=8.5, y_length=3.1, tips=False,
            axis_config={"color": FG, "stroke_width": 2},
        ).move_to(DOWN * 1.45)
        x_lab = Text("iteration", font_size=22, color=FG).next_to(axes.x_axis, DOWN, buff=0.5)
        y_lab = MathTex(r"\text{TTI}", font_size=30, color=FG).next_to(axes, UP, buff=0.15).align_to(axes, LEFT)
        x_ticks = VGroup(*[
            MathTex(str(v), font_size=26, color=FG).next_to(axes.c2p(v, 1), DOWN, buff=0.12)
            for v in [0, 48, 60]])
        y_ticks = VGroup(*[
            MathTex(t, font_size=26, color=FG).next_to(axes.c2p(0, v), LEFT, buff=0.12)
            for t, v in [("1", 1), ("1.5", 1.5), ("2", 2), ("2.5", 2.5)]])
        illus = Text("illustration", font_size=20, slant=ITALIC, color=MUTED)
        illus.next_to(axes, UP, buff=0.15).align_to(axes, RIGHT)

        freeze = Rectangle(
            width=axes.c2p(60, 1)[0] - axes.c2p(48, 1)[0],
            height=axes.c2p(0, 2.5)[1] - axes.c2p(0, 1)[1],
            fill_color=MUTED, fill_opacity=0.15, stroke_width=0,
        ).move_to(axes.c2p(54, 1.75))
        freeze_lab = Text("frozen\n(last 20 %)", font_size=20, color=MUTED,
                          line_spacing=0.8).move_to(axes.c2p(54, 1.25))

        # Smoothed update with a simple feedback: higher prices -> less congestion
        base = 2.2
        tti = [base]
        for k in range(60):
            if k + 1 >= 48:
                tti.append(tti[-1])
                continue
            # measured congestion settles around 1.6, with some noise
            measured = 1.6 + 0.12 * math.sin(1.7 * k) + 0.06 * math.cos(3.1 * k)
            tti.append(0.7 * tti[-1] + 0.3 * measured)
        dyn_line = VMobject(color=C_K, stroke_width=5)
        dyn_line.set_points_as_corners([axes.c2p(k, v) for k, v in enumerate(tti)])
        fix_line = DashedLine(axes.c2p(0, base), axes.c2p(60, base),
                              color=MUTED, stroke_width=3)
        fix_tag = Text("Fixed (B)", font_size=20, color=MUTED).next_to(axes.c2p(60, base), RIGHT, buff=0.12)
        dyn_tag = Text("Dynamic (C)", font_size=20, color=C_K).next_to(axes.c2p(60, tti[-1]), RIGHT, buff=0.12)

        self.play(Create(axes), FadeIn(x_lab), FadeIn(y_lab), FadeIn(x_ticks), FadeIn(y_ticks), FadeIn(illus))
        self.play(Create(fix_line), FadeIn(fix_tag))
        self.wait(0.8)
        self.play(Create(dyn_line), run_time=3, rate_func=linear)
        self.play(FadeIn(dyn_tag))
        self.play(FadeIn(freeze), FadeIn(freeze_lab))
        self.wait(3)
