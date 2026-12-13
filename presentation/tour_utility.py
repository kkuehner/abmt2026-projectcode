"""
MobilityCoins - Video 3: Tour utility with credit budget

Render (from the folder that contains this file):
    manim -pql tour_utility.py TourUtility     # quick low-quality preview
    manim -pqh tour_utility.py TourUtility     # 1080p60 for the presentation

White background by default (LIGHT_THEME = True). For a transparent video add -t:
    manim -qh -t tour_utility.py TourUtility   # writes a .mov with alpha channel
"""

from manim import *

# --------------------------------------------------------------------------
# Settings (same look as trip_utility.py)
# --------------------------------------------------------------------------
LIGHT_THEME = True

BG = WHITE if LIGHT_THEME else "#0f1117"
FG = BLACK if LIGHT_THEME else WHITE
MUTED = GREY_D if LIGHT_THEME else GREY_B
config.background_color = BG

C_U = TEAL_D if LIGHT_THEME else TEAL_B        # tour utility
C_SUM = BLUE_D if LIGHT_THEME else BLUE_B      # sum of trip utilities
C_F = RED_D if LIGHT_THEME else RED_B          # penalty f
C_W = GREY_BROWN                               # scarcity weight w
C_PRICE = GOLD_E if LIGHT_THEME else YELLOW    # beta_C * v_C
C_CRED = ORANGE                                # credits of the tour
C_S = PURPLE_D if LIGHT_THEME else PINK        # scarcity s
C_K = MAROON_D if LIGHT_THEME else MAROON_B    # exponent k
C_N = GREEN_D if LIGHT_THEME else GREEN_B      # N_future
C_B = BLUE_E if LIGHT_THEME else BLUE_C        # budget B_n
C_USED = DARK_BROWN if LIGHT_THEME else LIGHT_BROWN  # C_used

HOLD = 2.2      # seconds each term stays highlighted
LEGEND_TOP = -0.75


class TourUtility(Scene):
    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def build_legend(self, entries, top=LEGEND_TOP):
        """entries: list of (symbol_tex, meaning, value, color)."""
        rows = VGroup()
        for i, (sym, meaning, value, col) in enumerate(entries):
            y = top - i * 0.62
            s = MathTex(sym, font_size=38, color=col).move_to([0, y, 0])
            m = Text(meaning, font_size=25, color=FG).move_to([0, y, 0])
            v = (Text(value, font_size=25, color=col) if value else VectorizedPoint()).move_to([0, y, 0])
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

    def walk_terms(self, targets, rows):
        """Highlight targets[i] in the formula together with legend row i."""
        highlight = None
        for i, (target, col) in enumerate(targets):
            new_box = SurroundingRectangle(target, color=col, buff=0.1,
                                           corner_radius=0.08)
            anims = [target.animate.set_color(col),
                     FadeIn(rows[i], shift=0.25 * RIGHT)]
            anims.append(Create(new_box) if highlight is None
                         else ReplacementTransform(highlight, new_box))
            if i > 0:
                anims.append(rows[i - 1].animate.set_opacity(0.45))
            self.play(*anims, run_time=1.0)
            self.wait(HOLD)
            highlight = new_box
        self.play(FadeOut(highlight), rows.animate.set_opacity(1.0), run_time=0.6)
        self.wait(1.2)

    # ------------------------------------------------------------------
    def construct(self):
        # ==============================================================
        # 1) U_tour = sum of trip utilities - f
        # ==============================================================
        eq1 = MathTex(
            r"U_{\text{tour}}", r"=", r"\sum_{j \in \text{tour}} V_{nj,m_j}", r"-", r"f",
            font_size=58, color=FG,
        ).move_to(UP * 2.75)
        U, _, SUM, _, F1 = eq1

        self.play(Write(eq1), run_time=1.8)
        self.wait(0.8)

        rows1, box1 = self.build_legend([
            (r"U_{\text{tour}}", "Tour utility", "", C_U),
            (r"\sum V", "Sum of trip utilities", "previous slide", C_SUM),
            (r"f", "Budget penalty", "below", C_F),
        ], top=0.6)
        self.play(Create(box1), run_time=0.6)
        self.walk_terms([(U, C_U), (SUM, C_SUM), (F1, C_F)], rows1)
        self.play(FadeOut(rows1), FadeOut(box1))

        # ==============================================================
        # 2) f = w * beta_C * v_C * c_tour * s^k
        # ==============================================================
        eq2 = MathTex(
            r"f", r"=", r"w", r"\cdot", r"\beta_C", r"\cdot", r"v_C",
            r"\cdot", r"c_{\text{tour}}", r"\cdot", r"s^{k}",
            font_size=58, color=FG,
        ).move_to(UP * 1.45)
        F2, _, W, _, BETA, DOTB, VAL, _, CT, _, SK = eq2
        F2.set_color(C_F)
        S_GLYPH, K_GLYPH = SK[0], SK[1]

        self.play(TransformFromCopy(F1, F2))
        self.play(Write(VGroup(*eq2[1:])), run_time=1.5)

        rows2, box2 = self.build_legend([
            (r"w", "Scarcity weight", "1.0", C_W),
            (r"\beta_C v_C", "Cost per credit", "0.0951", C_PRICE),
            (r"c_{\text{tour}}", "Credits of the tour", "", C_CRED),
            (r"s", "Scarcity", "0 to 1", C_S),
            (r"k", "Scarcity exponent", "2.0", C_K),
        ])
        self.play(Create(box2), run_time=0.6)
        self.walk_terms([
            (W, C_W),
            (VGroup(BETA, DOTB, VAL), C_PRICE),
            (CT, C_CRED),
            (S_GLYPH, C_S),
            (K_GLYPH, C_K),
        ], rows2)
        self.play(FadeOut(rows2), FadeOut(box2))

        # ==============================================================
        # 3) s = clamp( (c_tour + N_future) / (B_n - C_used), 0, 1 )
        # ==============================================================
        num = MathTex(r"c_{\text{tour}}", r"+", r"N_{\text{future}}",
                      font_size=50, color=FG)
        den = MathTex(r"B_n", r"-", r"C_{\text{used}}", font_size=50, color=FG)
        bar = Line(LEFT, RIGHT, color=FG, stroke_width=3)
        bar.set_width(max(num.width, den.width) + 0.25)
        frac = VGroup(num, bar, den).arrange(DOWN, buff=0.14)
        s_lhs = MathTex(r"s", r"=", r"\text{clamp}", font_size=58, color=FG)
        lpar = MathTex(r"\Big(", font_size=58, color=FG).stretch_to_fit_height(frac.height * 1.05)
        rpar = MathTex(r"\Big)", font_size=58, color=FG).stretch_to_fit_height(frac.height * 1.05)
        tail = MathTex(r",\ 0,\ 1", font_size=58, color=FG)
        eq3 = VGroup(s_lhs, lpar, frac, tail, rpar).arrange(RIGHT, buff=0.12)
        tail.align_to(s_lhs, DOWN)
        eq3.move_to(UP * 0.55)
        s_lhs[0].set_color(C_S)
        num[0].set_color(C_CRED)

        # Make room: drop the first line, move f up
        self.play(FadeOut(eq1), eq2.animate.move_to(UP * 2.75))
        self.play(TransformFromCopy(S_GLYPH, s_lhs[0]))
        self.play(Write(VGroup(s_lhs[1:], lpar, frac, tail, rpar)), run_time=1.8)

        rows3, box3 = self.build_legend([
            (r"N_{\text{future}}", "Min. credits for the rest of the day", "", C_N),
            (r"B_n", "Credit budget", "", C_B),
            (r"C_{\text{used}}", "Credits used earlier today", "", C_USED),
        ], top=-1.35)
        self.play(Create(box3), run_time=0.6)
        self.walk_terms([(num[2], C_N), (den[0], C_B), (den[2], C_USED)], rows3)

        # Braces: needed vs. left
        b_num = Brace(num, UP, buff=0.08, color=MUTED)
        t_num = Text("needed today", font_size=22, color=MUTED).next_to(b_num, UP, buff=0.06)
        clamp_note = Tex(r"$s = 1$ if balance $\le 0$", font_size=34,
                         color=MUTED).move_to(DOWN * 1.45)
        b_den = Brace(den, DOWN, buff=0.08, color=MUTED)
        t_den = Text("balance left", font_size=22, color=MUTED).next_to(b_den, DOWN, buff=0.06)
        self.play(FadeOut(rows3), FadeOut(box3))
        self.play(GrowFromCenter(b_num), FadeIn(t_num), GrowFromCenter(b_den), FadeIn(t_den))
        self.wait(1.5)
        self.play(FadeIn(clamp_note, shift=0.2 * LEFT))
        self.wait(2.5)

        # ==============================================================
        # 4) Current values + what it means
        # ==============================================================
        self.play(*[FadeOut(m) for m in self.mobjects])

        final = MathTex(r"f", r"=", r"0.0951", r"\cdot", r"c_{\text{tour}}", r"\cdot", r"s^{2}",
                        font_size=66, color=FG).move_to(UP * 2.6)
        final[0].set_color(C_F)
        final[2].set_color(C_PRICE)
        final[4].set_color(C_CRED)
        final[6].set_color(C_S)
        self.play(Write(final), run_time=1.5)
        self.wait(0.8)

        # Small plot: extra cost per credit = 0.0951 * s^2
        axes = Axes(
            x_range=[0, 1, 0.25], y_range=[0, 0.1, 0.025],
            x_length=4.6, y_length=3.0, tips=False,
            axis_config={"color": FG, "stroke_width": 2},
        ).move_to(RIGHT * 3.4 + DOWN * 0.9)
        x_lab = MathTex(r"s", font_size=36, color=C_S).next_to(axes.x_axis, DOWN, buff=0.2)
        y_lab = Text("extra cost per credit", font_size=20, color=FG)
        y_lab.next_to(axes, UP, buff=0.15).align_to(axes, LEFT)
        ticks = VGroup(
            MathTex("0", font_size=28, color=FG).next_to(axes.c2p(0, 0), DOWN, buff=0.15),
            MathTex("1", font_size=28, color=FG).next_to(axes.c2p(1, 0), DOWN, buff=0.15),
        )
        curve = axes.plot(lambda x: 0.0951 * x ** 2, x_range=[0, 1],
                          color=C_S, stroke_width=5)
        ref = DashedLine(axes.c2p(0, 0.0951), axes.c2p(1, 0.0951),
                         color=C_PRICE, stroke_width=2)
        ref_lab = MathTex(r"0.0951", font_size=28, color=C_PRICE).next_to(ref, LEFT, buff=0.15)

        self.play(Create(axes), FadeIn(x_lab), FadeIn(y_lab), FadeIn(ticks))
        self.play(Create(curve), FadeIn(ref), FadeIn(ref_lab), run_time=1.5)

        tracker = ValueTracker(0.0)
        dot = always_redraw(lambda: Dot(
            axes.c2p(tracker.get_value(), 0.0951 * tracker.get_value() ** 2),
            radius=0.1, color=C_F))

        def bullet(tex, col):
            d = Dot(radius=0.07, color=col)
            t = Tex(tex, font_size=40, color=FG)
            return VGroup(d, t).arrange(RIGHT, buff=0.25)

        b1 = bullet(r"Plenty left: $s \approx 0$, no penalty", C_N)
        b2 = bullet(r"Fully tight: $s = 1$, credits count double", C_F)
        bullets = VGroup(b1, b2).arrange(DOWN, aligned_edge=LEFT, buff=0.6)
        bullets.move_to(LEFT * 3.2 + DOWN * 0.9)

        self.play(FadeIn(dot), FadeIn(b1, shift=0.25 * RIGHT))
        self.wait(2.2)
        self.play(tracker.animate.set_value(1.0), FadeIn(b2, shift=0.25 * RIGHT),
                  run_time=2.5, rate_func=smooth)
        self.wait(3)