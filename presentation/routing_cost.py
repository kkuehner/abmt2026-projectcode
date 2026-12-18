"""MobilityCoins - Car routing cost for residents.

Render from the presentation folder:
    manim -qh routing_cost.py RoutingCost
"""

from manim import *

from utility import BG, C_BASE, C_BETA, C_CRED, C_VAL, FG, MUTED

config.background_color = BG


class RoutingCost(Scene):
    def construct(self):
        title = Text("Car routing for residents", font_size=30, color=FG).move_to(UP * 3.1)
        formula = MathTex(
            r"D_l(t)", r"=", r"D_l^{\text{base}}(t)", r"+",
            r"\tau_C", r"\cdot", r"c_l(t)",
            font_size=64, color=FG,
        ).move_to(UP * 1.9)
        terms = [
            (formula[2], r"D_l^{\text{base}}(t)", "Existing link cost", C_BASE),
            (formula[4], r"\tau_C", "4 minutes per credit", C_BETA),
            (formula[6], r"c_l(t)", "Congestion credits at link entry", C_CRED),
        ]

        rows = VGroup()
        for term, symbol, label, color in terms:
            term.set_color(color)
            rows.add(VGroup(
                MathTex(symbol, font_size=38, color=color),
                Text(label, font_size=26, color=FG),
            ))
        rows.arrange(DOWN, buff=0.28)
        symbol_width = max(symbol.width for symbol, _ in rows)
        for symbol, label in rows:
            symbol.set_x(0)
            label.set_x(symbol_width / 2 + 0.45, direction=LEFT)
        rows.move_to(DOWN * 0.45)
        legend = SurroundingRectangle(rows, color=MUTED, buff=0.32, corner_radius=0.15,
                                      stroke_width=1.5)

        self.play(FadeIn(title), Write(formula), run_time=1.5)
        self.play(Create(legend), LaggedStart(*(FadeIn(row) for row in rows), lag_ratio=0.3),
                  run_time=1.4)
        self.wait(2.6)

        example = Text("Example route choice", font_size=28, color=FG)
        columns = [Text(label, font_size=25, color=FG)
                   for label in ("Route", "Base cost", "Link credits", "Total cost")]
        table = Table(
            [["A", "8 min", "1", "12 min"], ["B", "10 min", "0", "10 min"]],
            col_labels=columns,
            element_to_mobject=lambda value: Text(value, font_size=28, color=FG),
            include_outer_lines=True,
            h_buff=0.55,
            v_buff=0.35,
            line_config={"color": MUTED, "stroke_width": 1.5},
        )
        comparison = VGroup(example, table).arrange(DOWN, buff=0.3).move_to(DOWN * 0.95)
        best_route = table.get_rows()[-1]
        outline = table.get_cell((3, 4), color=C_VAL, stroke_width=4)
        self.play(FadeOut(rows), FadeOut(legend), FadeIn(comparison), run_time=0.9)
        self.wait(1.6)
        self.play(Create(outline), best_route.animate.set_color(C_VAL), run_time=0.8)
        self.wait(4.5)
