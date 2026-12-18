"""
MobilityCoins - Video 3: Tour utility with credit budget

Render (from the folder that contains this file):
    manim -pql tour_utility.py TourUtility     # quick low-quality preview
    manim -pqh tour_utility.py TourUtility     # 1080p60 for the presentation

Theme follows utility.py. For a transparent video add -t:
    manim -qh -t tour_utility.py TourUtility   # writes a .mov with alpha channel
"""

from manim import *

from utility import BG, C_BASE, C_BETA, C_CRED, C_RES, C_V, C_VAL, FG, LIGHT_THEME, MUTED

config.background_color = BG

C_U = "#AB167B" if LIGHT_THEME else "#FF80D3"  # tour utility
C_F = C_BASE  # budget penalty
C_S = C_RES   # scarcity
C_W = "#BB4300" if LIGHT_THEME else "#FFAB63"  # scarcity weight
C_K = "#006E81" if LIGHT_THEME else "#6DE5EE"  # scarcity exponent
C_USED = "#A23170" if LIGHT_THEME else "#FDA0CF"  # credits already used

HOLD = 2.2      # seconds each term stays highlighted
LEGEND_TOP = -0.75


class TourUtility(Scene):
    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def build_legend(self, entries, top=LEGEND_TOP):
        """entries: list of (symbol_tex, meaning, color)."""
        rows = VGroup()
        for i, (sym, meaning, col) in enumerate(entries):
            y = top - i * 0.62
            s = MathTex(sym, font_size=38, color=col, tex_to_color_map={
                r"\beta_C": C_BETA, r"v_C": C_VAL,
            }).move_to([0, y, 0])
            m = Text(meaning, font_size=25, color=FG).move_to([0, y, 0])
            rows.add(VGroup(s, m))
        sym_w = max(r[0].width for r in rows)
        for r in rows:
            r[0].set_x(sym_w / 2)
            r[1].set_x(sym_w + 0.45, direction=LEFT)
        rows.set_x(0)
        box = SurroundingRectangle(rows, buff=0.3, corner_radius=0.15,
                                   color=MUTED, stroke_width=1.5)
        return rows, box

    def walk_terms(self, targets, rows):
        """Highlight the (term, color) pairs for each legend row."""
        highlight = None
        for parts, row in zip(targets, rows):
            target = VGroup(*(term for term, _ in parts))
            box_color = parts[0][1] if len(parts) == 1 else MUTED
            new_box = SurroundingRectangle(target, color=box_color, buff=0.1,
                                           corner_radius=0.08)
            anims = [term.animate.set_color(col) for term, col in parts]
            anims.append(FadeIn(row, shift=0.25 * RIGHT))
            anims.append(Create(new_box) if highlight is None
                         else ReplacementTransform(highlight, new_box))
            self.play(*anims, run_time=1.0)
            self.wait(HOLD)
            highlight = new_box
        self.play(FadeOut(highlight), run_time=0.6)
        self.wait(1.2)

    # ------------------------------------------------------------------
    def construct(self):
        # ==============================================================
        # 1) U_tour = sum of trip utilities - f
        # ==============================================================
        eq1 = MathTex(
            r"U_{\text{tour}}", r"=", r"\sum_{j \in \text{tour}} V_{n,j,m_j}", r"-", r"f",
            font_size=58, color=FG,
        ).move_to(UP * 2.75)
        U, _, SUM, _, F1 = eq1

        self.play(Write(eq1), run_time=1.8)
        self.wait(0.8)

        rows1, box1 = self.build_legend([
            (r"U_{\text{tour}}", "Tour utility", C_U),
            (r"\sum V", "Sum of trip utilities", C_V),
            (r"f", "Budget penalty", C_F),
        ], top=0.6)
        self.play(Create(box1), run_time=0.6)
        self.walk_terms([[(U, C_U)], [(SUM, C_V)], [(F1, C_F)]], rows1)
        self.play(FadeOut(rows1), FadeOut(box1))

        # ==============================================================
        # 2) f = w * beta_C * v_C * c_tour * s^k
        # ==============================================================
        eq2 = MathTex(
            r"f", r"=", r"w", r"\cdot", r"\beta_C", r"\cdot", r"v_C",
            r"\cdot", r"c_{\text{tour}}", r"\cdot", r"s^{k}",
            font_size=58, color=FG,
        ).move_to(UP * 1.45)
        F2, _, W, _, BETA, _, VAL, _, CT, _, SK = eq2
        F2.set_color(C_F)
        S_GLYPH, K_GLYPH = SK[0], SK[1]

        self.play(TransformFromCopy(F1, F2))
        self.play(Write(VGroup(*eq2[1:])), run_time=1.5)

        rows2, box2 = self.build_legend([
            (r"w", "Scarcity weight", C_W),
            (r"\beta_C v_C", "Cost per credit", FG),
            (r"c_{\text{tour}}", "Credits of the tour", C_CRED),
            (r"s", "Scarcity (0 to 1)", C_S),
            (r"k", "Scarcity exponent", C_K),
        ])
        self.play(Create(box2), run_time=0.6)
        self.walk_terms([
            [(W, C_W)],
            [(BETA, C_BETA), (VAL, C_VAL)],
            [(CT, C_CRED)],
            [(S_GLYPH, C_S)],
            [(K_GLYPH, C_K)],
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
            (r"N_{\text{future}}", "Min. credits for the rest of the day", C_VAL),
            (r"B_n", "Credit budget", C_BASE),
            (r"C_{\text{used}}", "Credits used earlier today", C_USED),
        ], top=-1.35)
        self.play(Create(box3), run_time=0.6)
        self.walk_terms([[(num[2], C_VAL)], [(den[0], C_BASE)], [(den[2], C_USED)]], rows3)

        # Braces: needed vs. left
        b_num = Brace(num, UP, buff=0.08, color=C_CRED)
        t_num = Text("needed today", font_size=22, color=C_CRED).next_to(b_num, UP, buff=0.06)
        clamp_note = Tex(r"$s = 1$ if balance $\le 0$", font_size=34,
                         color=MUTED).move_to(DOWN * 1.45)
        b_den = Brace(den, DOWN, buff=0.08, color=C_CRED)
        t_den = Text("balance left", font_size=22, color=C_CRED).next_to(b_den, DOWN, buff=0.06)
        self.play(FadeOut(rows3), FadeOut(box3))
        self.play(GrowFromCenter(b_num), FadeIn(t_num), GrowFromCenter(b_den), FadeIn(t_den))
        self.wait(1.5)
        self.play(FadeIn(clamp_note, shift=0.2 * LEFT))
        self.wait(2.5)

        # ==============================================================
        # 4) Example of how scarcity changes the extra cost per credit
        # ==============================================================
        self.play(*[FadeOut(m) for m in self.mobjects])

        axes = Axes(
            x_range=[0, 1.1, 0.25], y_range=[0, 1.1, 0.25],
            x_length=8, y_length=4.5, tips=False,
            axis_config={"color": FG, "stroke_width": 2, "include_ticks": False},
        )
        x_lab = Text("Scarcity", font_size=28, color=C_S).next_to(axes.x_axis, DOWN, buff=0.25)
        y_lab = Text("Extra cost per credit", font_size=28, color=FG)
        y_lab.rotate(PI / 2).next_to(axes.y_axis, LEFT, buff=0.25)
        VGroup(axes, x_lab, y_lab).center()
        curve = axes.plot(lambda s: s ** 2, x_range=[0, 1], color=C_S, stroke_width=5)
        dot = Dot(curve.get_start(), radius=0.1, color=C_F)

        self.play(Create(axes), FadeIn(x_lab), FadeIn(y_lab))
        self.play(Create(curve), run_time=1.5)
        self.play(FadeIn(dot))
        self.play(MoveAlongPath(dot, curve), run_time=2.5)
        self.wait(3)
