# Math Exam JSON Schema Reference

Input JSON passed to `scripts/build_hwpx.py` must follow this structure.

```json
{
  "title": "Exam Title",
  "subtitle": "Optional subtitle",
  "problems": [
    {
      "number": 1,
      "source": "Optional unit or page label",
      "type": "multiple_choice",
      "stem": "Question text with inline $LaTeX$ math.",
      "figure": "optional_figure_filename.png",
      "box": {
        "title": "< 보 기 >",
        "lines": [
          "ㄱ. $x^2+1$",
          "ㄴ. $x-1$"
        ]
      },
      "choices": [
        "Option 1",
        "Option 2",
        "Option 3",
        "Option 4",
        "Option 5"
      ],
      "answer_display": "②",
      "solution_steps": [
        "Step 1 with inline $LaTeX$.",
        "Step 2 concluding the final answer."
      ]
    }
  ]
}
```

## Field Notes

- `type`: `"multiple_choice"` (renders a 5-choice borderless grid table) or `"short_answer"`.
- `stem`, `box.lines`, `choices`, `answer_display`, `solution_steps`: Wrap all math expressions in single dollar signs `$...$`.
- `figure`: Optional PNG filename located inside the `--figures` directory. Omit when the problem has no diagram.
- `box`: Optional bordered box for `< 보 기 >` or `< 조 건 >` blocks.
