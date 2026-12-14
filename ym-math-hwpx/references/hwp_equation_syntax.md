# Hancom HWP Equation Syntax Reference

The script `scripts/latex_to_hwp_eq.py` converts standard LaTeX math strings into Hancom OWPML `<hp:equation><hp:script>` syntax and lints the output.

## Supported Mappings

| Math Element | LaTeX Input | Hancom Equation Script |
| :--- | :--- | :--- |
| Fraction | `\frac{a}{b}` | `{a} over {b}` |
| Square root | `\sqrt{x+1}` | `sqrt {x+1}` |
| Overline / Conjugate | `\overline{z+zi}` | `bar {z+zi}` |
| Roman text | `\mathrm{ABCD}` | `rm {ABCD}` |
| Greek letters | `\alpha, \beta, \gamma, \delta` | `alpha, beta, gamma, delta` |
| Inequalities | `\leq, \geq, \neq` | `<=, >=, !=` |
| Operators | `\times, \cdot, \pm, \rightarrow` | `times, cdot, +-, rightarrow` |
| System of equations | `\begin{cases} a \\ b \end{cases}` | `left \{ pile { a # b } right .` |
| Matrix (parentheses) | `\begin{pmatrix} a & b \\ c & d \end{pmatrix}` | `left ( matrix { a & b # c & d } right )` |
| Matrix (brackets) | `\begin{bmatrix} a & b \\ c & d \end{bmatrix}` | `left [ matrix { a & b # c & d } right ]` |

## Linting Rules

- No unescaped LaTeX command tokens (`\frac`, `\sqrt`, etc.) may remain in `<hp:script>`.
- All unescaped braces `{` and `}` must be balanced.
- Inline equations use `treatAsChar="1"`, `font="HYhwpEQ"`, `version="Equation Version 60"`.
