# Compteur de manifestation 3.5.0

Robustness and tooling release. The counting engine is **unchanged** — `compteur/` and `config/`
diff empty against 3.4.0, so the same settings give the same totals. No setting, no profile and no
configuration key changes.

## Added

- **Annotator — assisted mode** (`tools/annotateur.py`). The engine pre-fills the annotation
  session with its own crossings (position included); the operator adds the ones it missed and
  removes the false ones. The engine computation runs in a referenced `QThread` that is never
  destroyed while running, and the console is redirected to the journal when the tool is started
  without one (`pythonw`). The blind bench remains the reference — assisted mode is a starting
  point, not a truth.
- **Positioned crossings** (`tools/verite_terrain.py`). `evenements_moteur()` returns frame, x and
  y for every engine crossing, which is what feeds the pre-fill above.

## Fixed

- **Engine error during analysis.** The batch inference in `_tick` is wrapped: a model error now
  stops the analysis cleanly and is reported to the operator, instead of the timer raising on every
  tick.
- **Annotator close.** The engine worker is awaited with a 5-second bound (`wait(5000)`) instead of
  an infinite `wait()`; a timeout is logged and the close proceeds — a running `QThread` is never
  destroyed.
- **Keyboard shortcuts while typing.** Space / Enter / S / → are disarmed while an editable field
  has focus, through the native `ShortcutOverride` accepted by an application event filter
  (direct `QObject`-receiver connections kept, per the threading rule).
- **Build wiring.** `.gitignore` was un-ignoring a phantom `crowd-counter-v2.spec`; the negation now
  targets `crowd-counter.spec`. `tools/injection_probe.py` is rebound as the spec's `runtime_hooks`
  (the frozen-binary probe depends on it).
- **Dependencies.** `Pillow` and `scipy` removed from `requirements.txt` — no module in the
  repository imports them, and the spec already excluded them from the build.
- **Tests.** +5 → 822: updater rejecting a zip whose SHA-256 does not match (archive deleted, no
  staging, no swap), the exact "download → verify → stage → swap" order, engine error inside
  `_tick`, focus guard on shortcuts, bounded wait on annotator close.

## Upgrade notes

- Regular update path applies (green button, or « À propos » → check for updates). Nothing to
  reconfigure; profiles are kept.
- The annotator tool ships in the repository, not in the executable — it is a bench tool
  (`python tools/annotateur.py`), unchanged in that respect.
- Test suite: 822 passed, 1 skipped (dev-only ONNX↔torch parity, needs an exported graph).

**SHA-256**: ef57d364b30fa246c317aef0dbaf9ec70517274bcd9c24386e01ff9a4da691f6
