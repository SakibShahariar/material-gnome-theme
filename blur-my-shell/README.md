# Material GNOME — Blur My Shell preset (DRAFT)

A native Blur My Shell pipeline and matching Material GNOME Shell variant.
The effect stack is designed around Material GNOME's own surface hierarchy,
muted olive primary colour, rounded popup geometry and translucent Shell CSS.

**Status: draft. Nothing here has been run in a live GNOME session.**
The effect names, parameter names, value types and pipeline structure are
checked against Blur My Shell's own pipeline documentation, schema and
source. The helper currently uses the repository's checked-in default dark
palette; automatic regeneration from arbitrary Matugen palettes is not yet
implemented. Rendering, contrast over varied wallpapers and performance
still need live-session validation.

## Files

| File | What it is |
|---|---|
| `preset.json` | Machine-readable description of the two pipelines, their native Blur My Shell effects, and the default Material palette. |
| `apply-blur-preset.py` | Merges the two pipelines into Blur My Shell's GSettings **without replacing existing pipelines**, backs up previous settings, loads the dconf file, `--restore` undoes it, `--dry-run` prints the pipeline variant. |
| `material-gnome-blur.dconf` | Component settings only (panel, popup, overview, dock, …). Deliberately has no `pipelines` key — see below. |
| `../gnome-shell/gnome-shell-blur-template.css` | Palette-rendered Shell stylesheet variant with translucent Material surfaces. **The pipeline alone is not enough** — see "The CSS half". |

## The two pipelines

Blur My Shell ≥ 78 stores pipelines in the `pipelines` key
(`a{sa{sv}}`) of `org.gnome.shell.extensions.blur-my-shell`; each
component then names one pipeline id. Format reference:
`docs/pipelines.md` in aunetx/blur-my-shell.

### `material_gnome_overview` — for the Overview
1. `dual_kawase_blur` — radius 36, brightness 0.62
2. `color` — **surface** `#15140c` at alpha 0.36, normal blend
3. `color` — **primary** `#d2c972` at alpha 0.035, normal blend

The overview gets the deeper treatment: it should feel like a Material
surface while still allowing the wallpaper to show through. The low
primary alpha adds a quiet olive cast without turning the blur yellow.

### `material_gnome_shell` — for panel, popups, dock, switchers and application menus
1. `dual_kawase_blur` — radius 30, brightness 0.72
2. `luminosity` — saturation ×1.02
3. `color` — **surface_container** `#212017` at alpha 0.22, normal blend
4. `color` — **primary** `#d2c972` at alpha 0.025, normal blend
5. `noise` — 0.025, lightness 0.5

This stack is intentionally restrained. The companion Shell CSS already
paints translucent Material surfaces, so the pipeline only grades the
captured backdrop. A strong second surface overlay would make the result
muddy and hide wallpaper detail.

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
- **Application windows: dynamic blur, whitelist mode.** The preset enables
  application and application-menu blur, with `enable-all=false`. The helper
  adds a starter whitelist of Nautilus, Settings, Text Editor, Calculator,
  Calendar and GNOME Software while preserving existing selections. Add or
  remove apps in Blur My Shell Preferences → Applications. This avoids
  unexpectedly blurring terminals, browsers, video players or every window.
  Selected windows use 230/255 opacity so the blur is visible; fullscreen
  windows and overview thumbnails are not blurred.
- **Application menus: enabled.** Blur My Shell 78 added application-menu
  blur; the preset uses the Material Shell pipeline and a 12px menu radius.
  Menu blur is most reliable for native Wayland applications; Xwayland and
  X11 application menus may not be supported.
- **Lockscreen blur: off.** GNOME already blurs the lockscreen
  wallpaper; stacking both looks wrong. (Iridescence does the same.)

## The CSS half (required)

With `override-background: false`, an opaque theme surface hides the
blur underneath it. The dedicated `gnome-shell/gnome-shell-blur-template.css`
variant therefore renders the affected Material surfaces with alpha
values around 0.72–0.78 using the same Matugen tokens as the regular
Shell theme. `scripts/apply-theme.py --blur` generates the matching
`gnome-shell/gnome-shell-blur.css`; install that variant when enabling
this preset. The blur pipeline and translucent CSS are a pair.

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
# Blur My Shell >= 78 installed and enabled, Material GNOME applied
python3 ./apply-blur-preset.py --dry-run   # inspect the pipelines first
python3 ./apply-blur-preset.py    # merge pipelines + load dconf
# plus the translucent surfaces: apply the blur variant of the Shell
# theme (see "The CSS half") — without it, popups stay opaque
python3 ./apply-blur-preset.py --restore   # undo
```

## Live-testing checklist (before this leaves draft)

- [ ] GNOME 49 / 50 / 51, Wayland: panel (each layout!), dock,
      Quick Settings, calendar, notifications, app folders, screenshot UI,
      GTK3/GTK4 application windows and their menus
- [ ] Radii: no square blur corners poking out behind rounded popups
- [ ] Contrast: Quick Settings and menus over a bright wallpaper —
      repo policy is 4.5:1 for core token pairs
- [ ] Bright wallpaper + light preset: this draft is generated from
      the dark default palette; light palettes need their own
      brightness/alpha pass (regenerate from the light `themes/*.json`)
- [ ] Application blur: test selected GTK3/GTK4 windows and their menus,
      focused/unfocused opacity, fullscreen exclusions and multi-monitor use
- [ ] Performance: dynamic popup and application blur at fractional scaling /
      multi-monitor; panel static blur artefacts on wallpaper change
- [ ] Restore: `--restore` returns Blur My Shell to the exact
      previous pipelines and component values

## Sources checked

- Blur My Shell schema + `docs/pipelines.md` (aunetx/blur-my-shell,
  master, settings-version 4)
- Iridescence `blur-my-shell.js` (pakovm-git/Iridescence) — pipeline
  ids, base+accent colour pattern, backup/restore pattern, and the
  component preset this draft diverges from on radii, panel/dock
  static blur and lockscreen
- Material GNOME `COLORS.md`, `scripts/apply-theme.py`,
  `gtk-4.0/colors.css`, `gnome-shell/gnome-shell-template.css`
  (SakibShahariar/material-gnome-theme, master @ b8742c7)
