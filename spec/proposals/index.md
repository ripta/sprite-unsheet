# Proposals

Design proposals for `sprite-unsheet`. Numbered sequentially as `SPRITE-NNN`; numbers are permanent and never reused.

| Proposal | Description | Status |
|----------|-------------|--------|
| [SPRITE-001](SPRITE-001-sprite-unsheet-cli.md) | Sprite sheet slicing CLI | implemented |
| [SPRITE-002](SPRITE-002-label-fraction-detection.md) | Label-fraction detection misfires across reference fixtures | scheduled |
| [SPRITE-003](SPRITE-003-keying-auto-detection.md) | Keying auto-detection misclassifies the gopher fixtures | scheduled |
| [SPRITE-004](SPRITE-004-ocr-noise-threshold.md) | OCR auto-resolution flips on a single noise hit | scheduled |
| [SPRITE-005](SPRITE-005-pipeline-validation.md) | Pipeline validation: golden-file tests and empirical review | scheduled |

## Active dependency graph

```text
SPRITE-002  ←  SPRITE-004 (partial upstream)
SPRITE-003
SPRITE-005  ←  SPRITE-002, SPRITE-003, SPRITE-004
```
