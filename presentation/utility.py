"""
MobilityCoins - Video 1: Trip utility (mode choice)

Render (from the folder that contains this file):
    manim -pql utility.py TripUtility     # quick low-quality preview
    manim -pqh utility.py TripUtility     # 1080p60 for the presentation
    manim -pqk utility.py TripUtility     # 4K

White background by default (LIGHT_THEME = True). For a transparent video add -t:
    manim -qh -t utility.py TripUtility    # writes a .mov with alpha channel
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

# Match each formula term to its legend symbol with contrasting colors.
C_V = "#414856" if LIGHT_THEME else "#D1D5DB"
C_BASE = "#0055A6" if LIGHT_THEME else "#74BBFF"
C_BETA = "#A21C3A" if LIGHT_THEME else "#FF899E"
C_VAL = "#006348" if LIGHT_THEME else "#54D8AE"
C_CRED = "#765000" if LIGHT_THEME else "#FFC05D"
C_RES = "#63318F" if LIGHT_THEME else "#CBA2FF"

HOLD = 2.4  # seconds each term stays highlighted


class TripUtility(Scene):
    def construct(self):
        # ------------------------------------------------------------------
        # Formula, split into its terms so each one can be colored
        # ------------------------------------------------------------------
        formula = MathTex(
            r"V_{n,j,m}", r"=", r"V^{\text{base}}_{n,j,m}", r"-",
            r"\beta_C", r"\cdot", r"v_C", r"\cdot", r"c_{j,m}", r"\cdot", r"R_n",
            font_size=72, color=FG,
        ).move_to(UP * 2.0)
        V, _, BASE, _, BETA, _, VAL, _, CRED, _, RES = formula

        self.play(Write(formula), run_time=2)
        self.wait(0.8)

        # ------------------------------------------------------------------
        # Legend rows: (term in formula, symbol, meaning, color)
        # ------------------------------------------------------------------
        terms = [
            (V, r"V_{n,j,m}", "Trip utility", C_V),
            (BASE, r"V^{\text{base}}_{n,j,m}", "Calibrated mode choice utility", C_BASE),
            (BETA, r"\beta_C", "Cost coefficient", C_BETA),
            (VAL, r"v_C", "Value of one credit", C_VAL),
            (CRED, r"c_{j,m}", "Credits charged", C_CRED),
            (RES, r"R_n", "Resident of Fribourg?", C_RES),
        ]

        rows = VGroup()
        top_y = 0.55
        for i, (_, sym, meaning, col) in enumerate(terms):
            y = top_y - i * 0.62
            s = MathTex(sym, font_size=40, color=col).move_to([0, y, 0])
            m = Text(meaning, font_size=25, color=FG).move_to([0, y, 0])
            rows.add(VGroup(s, m))
        # Align the descriptions after the widest symbol.
        sym_w = max(r[0].width for r in rows)
        for r in rows:
            r[0].set_x(sym_w / 2)
            r[1].set_x(sym_w + 0.45, direction=LEFT)
        rows.set_x(0)

        legend_box = SurroundingRectangle(rows, buff=0.3, corner_radius=0.15,
                                          color=MUTED, stroke_width=1.5)
        # The box is sized for all rows; show it empty first
        self.play(Create(legend_box), run_time=0.8)

        # ------------------------------------------------------------------
        # Highlight each term one after the other
        # ------------------------------------------------------------------
        highlight = None
        for i, (term, _, _, col) in enumerate(terms):
            new_box = SurroundingRectangle(term, color=col, buff=0.12,
                                           corner_radius=0.08)
            anims = [term.animate.set_color(col),
                     FadeIn(rows[i], shift=0.25 * RIGHT)]
            if highlight is None:
                anims.append(Create(new_box))
            else:
                anims.append(ReplacementTransform(highlight, new_box))
            self.play(*anims, run_time=1.0)
            self.play(Indicate(term, color=col, scale_factor=1.15), run_time=0.8)
            self.wait(HOLD)
            highlight = new_box

        self.play(FadeOut(highlight), run_time=0.6)
        self.wait(1.5)
