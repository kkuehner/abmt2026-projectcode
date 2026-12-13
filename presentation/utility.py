"""
MobilityCoins - Video 1: Trip utility (mode choice)

Render (from the folder that contains this file):
    manim -pql trip_utility.py TripUtility     # quick low-quality preview
    manim -pqh trip_utility.py TripUtility     # 1080p60 for the presentation
    manim -pqk trip_utility.py TripUtility     # 4K

White background by default (LIGHT_THEME = True). For a transparent video add -t:
    manim -qh -t trip_utility.py TripUtility    # writes a .mov with alpha channel
"""

from manim import *

# --------------------------------------------------------------------------
# Settings
# --------------------------------------------------------------------------
LIGHT_THEME = True

BG = WHITE if LIGHT_THEME else "#0f1117"
FG = BLACK if LIGHT_THEME else WHITE
MUTED = GREY_D if LIGHT_THEME else GREY_B
config.background_color = BG

# One color per term: used for the term in the formula and its legend row
C_V = TEAL_D if LIGHT_THEME else TEAL_B
C_BASE = BLUE_D if LIGHT_THEME else BLUE_B
C_BETA = GOLD_E if LIGHT_THEME else YELLOW
C_VAL = GREEN_D if LIGHT_THEME else GREEN_B
C_CRED = ORANGE
C_RES = PURPLE_D if LIGHT_THEME else PINK

HOLD = 2.4  # seconds each term stays highlighted


class TripUtility(Scene):
    def construct(self):
        # ------------------------------------------------------------------
        # Formula, split into its terms so each one can be colored
        # ------------------------------------------------------------------
        formula = MathTex(
            r"V_{nj,m}", r"=", r"V^{\text{base}}_{nj,m}", r"-",
            r"\beta_C", r"\cdot", r"v_C", r"\cdot", r"c_{j,m}", r"\cdot", r"R_n",
            font_size=72, color=FG,
        ).move_to(UP * 2.0)
        V, EQ, BASE, MINUS, BETA, DOT1, VAL, DOT2, CRED, DOT3, RES = formula

        self.play(Write(formula), run_time=2)
        self.wait(0.8)

        # ------------------------------------------------------------------
        # Legend rows: (term in formula, symbol, meaning, value, color)
        # ------------------------------------------------------------------
        terms = [
            (V, r"V_{nj,m}", "Trip utility",
             "output", C_V),
            (BASE, r"V^{\text{base}}", "Calibrated mode choice utility",
             "unchanged", C_BASE),
            (BETA, r"\beta_C", "Cost coefficient",
             "0.0951 per CHF", C_BETA),
            (VAL, r"v_C", "Value of one credit",
             "1.0 CHF", C_VAL),
            (CRED, r"c_{j,m}", "Credits charged",
             "next slide", C_CRED),
            (RES, r"R_n", "Resident of Fribourg?",
             "1 if yes, else 0", C_RES),
        ]

        rows = VGroup()
        top_y = 0.55
        for i, (_, sym, meaning, value, col) in enumerate(terms):
            y = top_y - i * 0.62
            s = MathTex(sym, font_size=40, color=col).move_to([0, y, 0])
            m = Text(meaning, font_size=25, color=FG).move_to([0, y, 0])
            v = Text(value, font_size=25, color=col).move_to([0, y, 0])
            rows.add(VGroup(s, m, v))
        # Column positions follow the widest entry of each column
        sym_w = max(r[0].width for r in rows)
        mean_w = max(r[1].width for r in rows)
        for r in rows:
            r[0].set_x(sym_w / 2)
            r[1].set_x(sym_w + 0.45, direction=LEFT)
            r[2].set_x(sym_w + 0.45 + mean_w + 0.8, direction=LEFT)
        rows.set_x(0)

        legend_box = SurroundingRectangle(rows, buff=0.3, corner_radius=0.15,
                                          color=MUTED, stroke_width=1.5)
        # The box is sized for all rows; show it empty first
        self.play(Create(legend_box), run_time=0.8)

        # ------------------------------------------------------------------
        # Highlight each term one after the other
        # ------------------------------------------------------------------
        highlight = None
        for i, (term, _, _, _, col) in enumerate(terms):
            new_box = SurroundingRectangle(term, color=col, buff=0.12,
                                           corner_radius=0.08)
            anims = [term.animate.set_color(col),
                     FadeIn(rows[i], shift=0.25 * RIGHT)]
            if highlight is None:
                anims.append(Create(new_box))
            else:
                anims.append(ReplacementTransform(highlight, new_box))
            if i > 0:  # dim the previous legend row
                anims.append(rows[i - 1].animate.set_opacity(0.45))
            self.play(*anims, run_time=1.0)
            self.play(Indicate(term, color=col, scale_factor=1.15), run_time=0.8)
            self.wait(HOLD)
            highlight = new_box

        self.play(FadeOut(highlight), rows[-1].animate.set_opacity(0.45))
        self.play(rows.animate.set_opacity(1.0), run_time=0.6)
        self.wait(1.5)

        # ------------------------------------------------------------------
        # beta_C * v_C = price of one credit in utility
        # ------------------------------------------------------------------
        price_group = VGroup(BETA, DOT1, VAL)
        brace = Brace(price_group, DOWN, buff=0.12, color=FG)
        brace_txt = MathTex(r"0.0951 \times 1.0 = 0.0951", r"\ \text{utility per credit}",
                            font_size=34, color=FG).next_to(brace, DOWN, buff=0.1)
        brace_txt[0].set_color(C_BETA)
        self.play(FadeOut(rows), FadeOut(legend_box))
        self.play(GrowFromCenter(brace), FadeIn(brace_txt, shift=0.2 * UP))
        self.wait(3)

        # ------------------------------------------------------------------
        # Insert current values (residents: R_n = 1)
        # ------------------------------------------------------------------
        self.play(FadeOut(brace), FadeOut(brace_txt))

        final = MathTex(
            r"V_{nj,m}", r"=", r"V^{\text{base}}_{nj,m}", r"-",
            r"0.0951", r"\cdot", r"c_{j,m}",
            font_size=72, color=FG,
        ).move_to(UP * 2.0)
        final[0].set_color(C_V)
        final[2].set_color(C_BASE)
        final[4].set_color(C_BETA)
        final[6].set_color(C_CRED)
        tag = Tex(r"residents ($R_n = 1$)", font_size=36, color=C_RES)
        tag.next_to(final, DOWN, buff=0.3)

        self.play(
            ReplacementTransform(VGroup(V, EQ, BASE, MINUS), VGroup(*final[0:4])),
            ReplacementTransform(VGroup(BETA, DOT1, VAL), final[4]),
            ReplacementTransform(DOT2, final[5]),
            ReplacementTransform(CRED, final[6]),
            FadeOut(VGroup(DOT3, RES), shift=0.3 * RIGHT),
            run_time=1.8,
        )
        self.play(FadeIn(tag, shift=0.2 * UP))
        self.wait(1.5)

        # ------------------------------------------------------------------
        # Takeaways
        # ------------------------------------------------------------------
        def bullet(text, col):
            dot = Dot(radius=0.07, color=col)
            t = Tex(text, font_size=38, color=FG)
            return VGroup(dot, t).arrange(RIGHT, buff=0.25)

        takeaways = VGroup(
            bullet("Cost per credit: 0.0951 utility", C_BETA),
            bullet("Equally weighted", C_CRED),
            bullet("Residents only", C_RES),
        ).arrange(DOWN, aligned_edge=LEFT, buff=0.45).move_to(DOWN * 1.0)

        for b in takeaways:
            self.play(FadeIn(b, shift=0.25 * RIGHT), run_time=0.8)
            self.wait(1.8)

        self.wait(2)