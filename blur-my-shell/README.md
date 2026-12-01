# Material GNOME — Blur My Shell preset (DRAFT)

A Blur My Shell preset designed for Material GNOME, modelled on how
Iridescence integrates with Blur My Shell, but as a **static preset +
companion CSS** instead of a runtime extension — because Material GNOME
is a static theme generated from a palette (`COLORS.md`,
`scripts/apply-theme.py`), and a preset is all it needs to ship.

**Status: draft. Nothing here has been run in a live GNOME session.**
Values are checked against the current Blur My Shell schema
(settings-version 4, Blur My Shell ≥ 76) and against Material GNOME's
own template, but blur, radii and contrast need visual validation.

## Files

| File | What it is |
|---|---|
| `preset.json` | Machine-readable spec. Colours are Material token names, so a future `apply-theme.py` step can regenerate the preset from any `themes/*.json`, exactly like `colors.css`. |
| `apply-blur-preset.py` | Merges the two pipelines into Blur My Shell's GSettings **without replacing existing pipelines**, backs up previous settings, loads the dconf file, `--restore` undoes it, `--dry-run` prints the pipeline variant. |
| `material-gnome-blur.dconf` | Component settings only (panel, popup, overview, dock, …). Deliberately has no `pipelines` key — see below. |
| `gnome-shell-blur-overrides.css` | Companion CSS that makes the blurred surfaces translucent. **The preset alone is not enough** — see "The CSS half". |

## The two pipelines

Blur My Shell ≥ 76 stores pipelines in the `pipelines` key
(`a{sa{sv}}`) of `org.gnome.shell.extensions.blur-my-shell`; each
component then names one pipeline id. Format reference:
`docs/pipelines.md` in aunetx/blur-my-shell.

### `material_gnome_overview` — for the Overview
1. `dual_kawase_blur` — radius 30, brightness 0.85
2. `color` — **surface** `#15140c` at alpha 0.55, normal blend
3. `color` — **primary** `#d2c972` at alpha 0.08, normal blend

Overview blur is static in Blur My Shell, so this pipeline is cheap.
The two colour effects follow Iridescence's base + accent pattern:
the base makes the overview read as the theme's surface instead of
generic blurred wallpaper, the accent is a faint Material tint.

### `material_gnome_shell` — for panel, popups, dock, folders, switchers
1. `dual_kawase_blur` — radius 45, brightness 0.95
2. `luminosity` — saturation ×1.05
3. `color` — **surface_container** `#212017` at alpha 0.25, normal blend
4. `noise` — 0.06, lightness 1.0 (only to break up banding)

Deliberately **not** Iridescence's radius 100: that is the maximum
value, costs the most GPU, and on small surfaces (menus, Quick
Settings) 45 already reads as frosted glass. Tune in one place —
`preset.json` — if live testing disagrees.

## Component choices that matter

- **`override-background: false` everywhere.** The theme owns the
  surface colour; Blur My Shell only blurs behind it. (Iridescence
  does the same, and tells users to disable "Override background"
  for popup blur.)
- **Popup corner radii are Material GNOME's, not the defaults.**
  Blur My Shell defaults are Quick Settings 36 / calendar 30; the
  Material GNOME template uses **Quick Settings 24, calendar 18,
  popup menus 12, notifications 18, dialogs 18, switchers/OSD 18,
  screenshot panel 32**. The Blur My Shell v78 release post warned
  that themes overriding Quick Settings radius/shadows can break the
  blur look — matching the radii is the fix.
- **Panel radius stays 0 in Blur My Shell.** Material GNOME's panel
  shape comes from its swappable layouts (0px, 10px, 50px, 999px…);
  no single Blur My Shell radius can match them all, and `#panel`
  is already transparent in the base template.
- **Panel + dock: static blur.** Cheaper, and Blur My Shell itself
  recommends static blur to avoid panel artefacts. **Popups: dynamic**,
  because they open over applications, not just wallpaper.
- **Applications blur: off, `enable-all: false`.** Opt-in only, via
  the whitelist. Blurring every app also fades its text and icons.
- **Lockscreen blur: off.** GNOME already blurs the lockscreen
  wallpaper; stacking both looks wrong. (Iridescence does the same.)

## The CSS half (required)

With `override-background: false`, an opaque theme surface hides the
blur underneath it. Stock Material GNOME paints popups, Quick
Settings, dialogs and the dash with opaque `surface_container` /
`surface_container_high`, so the preset must ship with translucent
versions of just those surfaces — `gnome-shell-blur-overrides.css`
in this draft, at alpha 0.65–0.78.

For the repo, the clean integration is a **blur variant in
`gnome-shell/gnome-shell-template.css`**, rendered by
`scripts/apply-theme.py` from the same palette, not a hand-appended
file. Alphas below ~0.6 on Quick Settings would break the repo's own
4.5:1 contrast policy (`COLORS.md`) over bright wallpapers.

## Why pipelines are merged by a script, not a dconf file

`pipelines` is a single dictionary containing *all* pipelines,
including the built-ins (`pipeline_default`, Liquid Glass, Vapor
Glass…). A dconf load that sets it would silently delete the user's
other pipelines. `apply-blur-preset.py` therefore reads the current
dictionary, adds/replaces only `material_gnome_overview` and
`material_gnome_shell`, saves the previous value (plus the previous
component values) to `~/.local/share/material-gnome-blur/state.json`,
and `--restore` puts them back — the same backup/restore pattern
Iridescence uses.

## Try it

```sh
# Blur My Shell >= 76 installed and enabled, Material GNOME applied
python3 ./apply-blur-preset.py --dry-run   # inspect the pipelines first
python3 ./apply-blur-preset.py    # merge pipelines + load dconf
# plus the translucent surfaces: apply the blur variant of the Shell
# theme (see "The CSS half") — without it, popups stay opaque
python3 ./apply-blur-preset.py --restore   # undo
```

## Live-testing checklist (before this leaves draft)

- [ ] GNOME 49 / 50 / 51, Wayland: panel (each layout!), dock,
      Quick Settings, calendar, notifications, app folders, screenshot UI
- [ ] Radii: no square blur corners poking out behind rounded popups
- [ ] Contrast: Quick Settings and menus over a bright wallpaper —
      repo policy is 4.5:1 for core token pairs
- [ ] Bright wallpaper + light preset: this draft is generated from
      the dark default palette; light palettes need their own
      brightness/alpha pass (regenerate from the light `themes/*.json`)
- [ ] Performance: dynamic popup blur at fractional scaling /
      multi-monitor; panel static blur artefacts on wallpaper change
- [ ] Restore: `--restore` returns Blur My Shell to the exact
      previous pipelines and component values

## Sources checked

- Blur My Shell schema + `docs/pipelines.md` (aunetx/blur-my-shell,
  master, settings-version 4)
- Iridescence `blur-my-shell.js` (pakovm-git/Iridescence) — pipeline
  ids, base+accent colour pattern, backup/restore pattern, and the
  component preset this draft diverges from on radii, panel/dock
  static blur, lockscreen, and applications blur
- Material GNOME `COLORS.md`, `scripts/apply-theme.py`,
  `gtk-4.0/colors.css`, `gnome-shell/gnome-shell-template.css`
  (SakibShahariar/material-gnome-theme, master @ b8742c7)
