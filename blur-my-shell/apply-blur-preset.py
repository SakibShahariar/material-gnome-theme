#!/usr/bin/env python3
"""Apply / restore the Material GNOME Blur My Shell preset (DRAFT).

What this does, and why it is a script instead of only a dconf file:

Blur My Shell stores *all* pipelines in one GSettings key,
`org.gnome.shell.extensions.blur-my-shell pipelines` (type a{sa{sv}}).
Writing that key wholesale would delete the user's other pipelines and
the built-in defaults, so this script merges the two Material GNOME
pipelines into the existing dictionary — the same approach Iridescence
uses — and leaves every other pipeline and effect untouched.

It then loads the component settings from the bundled
material-gnome-blur.dconf with `dconf load`.

Before changing anything it saves the previous pipelines value and the
previous component values to
  ~/.local/share/material-gnome-blur/state.json
so `--restore` can put the saved settings back. Restore is a snapshot
rollback: changes made to Blur My Shell after applying this preset may
also be reverted.

Requires: python3-gi (Gio/GLib) and dconf, on a system where the
Blur My Shell schema is installed. Not tested on a live GNOME session —
this is a draft; check `journalctl -f` for Blur My Shell warnings the
first time you enable it.

Usage:
    ./apply-blur-preset.py            # merge pipelines + load dconf
    ./apply-blur-preset.py --restore  # undo both
    ./apply-blur-preset.py --dry-run  # print the pipelines that would be added
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

try:
    from gi.repository import Gio, GLib
except ImportError:
    print("apply-blur-preset: python3-gi (Gio/GLib) is required", file=sys.stderr)
    raise SystemExit(1)

SCHEMA = "org.gnome.shell.extensions.blur-my-shell"
STATE_DIR = Path.home() / ".local/share/material-gnome-blur"
STATE_FILE = STATE_DIR / "state.json"
HERE = Path(__file__).resolve().parent

# A small starter set of common GNOME GTK applications. These are merged
# into the user's whitelist rather than replacing their own selections.
DEFAULT_APPLICATIONS = (
    "org.gnome.Nautilus",
    "org.gnome.Settings",
    "org.gnome.TextEditor",
    "org.gnome.Calculator",
    "org.gnome.Calendar",
    "org.gnome.Software",
)

# Material GNOME's checked-in dark palette. These values are deliberately
# restrained: the companion Shell CSS supplies the translucent Material
# surfaces, so the pipeline only grades the blurred backdrop instead of
# painting a second opaque-looking surface over it.
SURFACE = (0.0824, 0.0784, 0.0471)          # #15140c
PRIMARY = (0.8235, 0.7882, 0.4471)          # #d2c972
SURFACE_CONTAINER = (0.1294, 0.1255, 0.0902)  # #212017


def effect(type_: str, id_: str, params: dict) -> GLib.Variant:
    return GLib.Variant(
        "a{sv}",
        {
            "type": GLib.Variant("s", type_),
            "id": GLib.Variant("s", id_),
            "params": GLib.Variant("a{sv}", params),
        },
    )


def d(value: float) -> GLib.Variant:
    return GLib.Variant("d", value)


def i(value: int) -> GLib.Variant:
    return GLib.Variant("i", value)


def pipelines_to_add() -> dict:
    """Build Material GNOME pipelines using Blur My Shell's native effects.

    Effect order matters: blur first, then the low-opacity Material tint,
    then the tiny primary wash. The theme's translucent Shell CSS provides
    the actual surface opacity and keeps text contrast under theme control.
    """
    return {
        "material_gnome_overview": {
            "name": GLib.Variant("s", "Material GNOME Overview"),
            "effects": GLib.Variant(
                "av",
                [
                    effect("dual_kawase_blur", "mg_overview_blur",
                           {"unscaled_radius": i(36), "brightness": d(0.62)}),
                    effect("color", "mg_overview_surface",
                           {"color": GLib.Variant("(dddd)", (*SURFACE, 0.36)),
                            "blend_mode": i(0)}),
                    effect("color", "mg_overview_accent",
                           {"color": GLib.Variant("(dddd)", (*PRIMARY, 0.035)),
                            "blend_mode": i(0)}),
                ],
            ),
        },
        "material_gnome_shell": {
            "name": GLib.Variant("s", "Material GNOME Frosted Surfaces"),
            "effects": GLib.Variant(
                "av",
                [
                    effect("dual_kawase_blur", "mg_shell_blur",
                           {"unscaled_radius": i(30), "brightness": d(0.72)}),
                    effect("luminosity", "mg_shell_luminosity",
                           {"saturation_multiplicator": d(1.02)}),
                    effect("color", "mg_shell_tint",
                           {"color": GLib.Variant("(dddd)", (*SURFACE_CONTAINER, 0.22)),
                            "blend_mode": i(0)}),
                    effect("color", "mg_shell_accent",
                           {"color": GLib.Variant("(dddd)", (*PRIMARY, 0.025)),
                            "blend_mode": i(0)}),
                    effect("noise", "mg_shell_noise",
                           {"noise": d(0.025), "lightness": d(0.5)}),
                ],
            ),
        },
    }

# Component keys set by material-gnome-blur.dconf, for backup/restore.
COMPONENT_KEYS = {
    "overview": ["blur", "pipeline", "style-components"],
    "panel": ["blur", "pipeline", "static-blur", "override-background",
              "style-panel", "corner-radius", "unblur-in-overview"],
    "dash-to-dock": ["blur", "pipeline", "static-blur", "override-background",
                     "style-dash-to-dock", "unblur-in-overview"],
    "popup": ["blur", "pipeline", "static-blur", "override-background",
              "preserve-shell-theme", "style-popup", "corner-radius",
              "menu-corner-radius", "candidate-corner-radius",
              "quick-settings-corner-radius", "submenu-corner-radius",
              "calendar-corner-radius", "notification-corner-radius",
              "osd-corner-radius", "osd-window-corner-radius",
              "resize-popup-corner-radius", "dialog-corner-radius",
              "osk-corner-radius"],
    "appfolder": ["blur", "pipeline", "style-dialogs", "blur-behind-folders"],
    "screenshot": ["blur", "pipeline"],
    "window-list": ["blur", "pipeline"],
    "coverflow-alt-tab": ["blur", "pipeline"],
    "lockscreen": ["blur"],
    "applications": ["blur", "pipeline", "static-blur", "opacity",
                     "dynamic-opacity", "blur-on-overview",
                     "unblur-when-fullscreen", "blur-menus",
                     "menu-corner-radius", "enable-all", "whitelist"],
}


_schema_source: Gio.SettingsSchemaSource | None = None


def schema_source() -> Gio.SettingsSchemaSource | None:
    """Default schema source, extended with the extension's own folder.

    Extensions installed from extensions.gnome.org keep their compiled
    schema inside the extension folder (``<ext>/schemas/gschemas.compiled``),
    which is NOT on the default GSettings schema path. Gio.Settings.new()
    then aborts with "Settings schema ... is not installed" even though
    Blur My Shell is installed and working — GNOME Shell loads that
    folder itself. Mirror that lookup here.
    """
    global _schema_source
    if _schema_source is not None:
        return _schema_source
    source = Gio.SettingsSchemaSource.get_default()
    if source is not None and source.lookup(SCHEMA, True) is not None:
        _schema_source = source
        return source
    roots = [
        Path.home() / ".local/share/gnome-shell/extensions",
        Path("/usr/share/gnome-shell/extensions"),
        Path("/usr/local/share/gnome-shell/extensions"),
    ]
    for root in roots:
        if not root.is_dir():
            continue
        for ext in sorted(root.glob("blur-my-shell@*")):
            schemas_dir = ext / "schemas"
            if (schemas_dir / "gschemas.compiled").exists():
                extended = Gio.SettingsSchemaSource.new_from_directory(
                    str(schemas_dir), source, False
                )
                if extended.lookup(SCHEMA, True) is not None:
                    _schema_source = extended
                    return extended
    return source


def lookup_schema(schema_id: str) -> Gio.SettingsSchema | None:
    source = schema_source()
    return None if source is None else source.lookup(schema_id, True)


def get_settings(child: str | None = None) -> Gio.Settings:
    if child:
        return Gio.Settings.new_full(
            lookup_schema(f"{SCHEMA}.{child}"),
            None,
            f"/org/gnome/shell/extensions/blur-my-shell/{child}/",
        )
    return Gio.Settings.new_full(lookup_schema(SCHEMA), None, None)


def main() -> int:
    args = set(sys.argv[1:])
    additions = pipelines_to_add()

    if "--dry-run" in args:
        variant = GLib.Variant("a{sa{sv}}", additions)
        print(variant.print_(True))
        return 0

    if lookup_schema(SCHEMA) is None:
        print("apply-blur-preset: Blur My Shell's settings schema was not "
              "found in the system schemas or in any blur-my-shell@* "
              "extension folder. Install Blur My Shell >= 78 (check it "
              "appears in Extension Manager), then re-run.", file=sys.stderr)
        return 1

    settings = get_settings()
    if not lookup_schema(SCHEMA).has_key("pipelines"):
        print("apply-blur-preset: this Blur My Shell version has no "
              "`pipelines` key (needs Blur My Shell >= 76)", file=sys.stderr)
        return 1

    applications_schema = lookup_schema(f"{SCHEMA}.applications")
    if (applications_schema is None
            or not applications_schema.has_key("blur-menus")
            or not applications_schema.has_key("whitelist")):
        print("apply-blur-preset: application-menu blur requires "
              "Blur My Shell >= 78", file=sys.stderr)
        return 1

    if "--restore" in args:
        if not STATE_FILE.exists():
            print("apply-blur-preset: no saved state to restore", file=sys.stderr)
            return 1
        state = json.loads(STATE_FILE.read_text())
        if state.get("pipelines_before") is not None:
            settings.set_value(
                "pipelines",
                GLib.Variant.parse(None, state["pipelines_before"], None, None),
            )
        else:
            settings.reset("pipelines")
        for child, keys in state.get("components", {}).items():
            child_settings = get_settings(child)
            for key, before in keys.items():
                if before is None:
                    child_settings.reset(key)
                else:
                    child_settings.set_value(
                        key, GLib.Variant.parse(None, before, None, None)
                    )
        STATE_FILE.unlink()
        print("Restored previous Blur My Shell settings.")
        return 0

    # Backup, once — re-running apply must not overwrite the original state.
    if not STATE_FILE.exists():
        state = {
            "pipelines_before": settings.get_user_value("pipelines") is not None
            and settings.get_value("pipelines").print_(True) or None,
            "components": {},
        }
        for child, keys in COMPONENT_KEYS.items():
            child_settings = get_settings(child)
            state["components"][child] = {
                key: (child_settings.get_user_value(key).print_(True)
                      if child_settings.get_user_value(key) is not None else None)
                for key in keys
                if lookup_schema(f"{SCHEMA}.{child}").has_key(key)
            }
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(json.dumps(state, indent=2))

    # Merge pipelines: keep everything the user already has.
    current = settings.get_value("pipelines")
    if current.get_type_string() != "a{sa{sv}}":
        print("apply-blur-preset: unsupported pipelines format "
              f"{current.get_type_string()}", file=sys.stderr)
        return 1
    # Merge at the Variant level. unpack() cannot be used here: it also
    # unwraps the inner 'v' values of existing pipelines to plain Python
    # objects. Keep every unrelated entry as-is, but replace our own IDs
    # so re-applying the preset never creates duplicate dictionary keys.
    builder = GLib.VariantBuilder(GLib.VariantType.new("a{sa{sv}}"))
    replaced_ids = set(additions)
    for idx in range(current.n_children()):
        entry = current.get_child_value(idx)
        existing_id = entry.get_child_value(0).get_string()
        if existing_id not in replaced_ids:
            builder.add_value(entry)
    for pipeline_id, pipeline in additions.items():
        builder.add_value(GLib.Variant("{sa{sv}}", (pipeline_id, pipeline)))
    if not settings.set_value("pipelines", builder.end()):
        print("apply-blur-preset: could not write pipelines", file=sys.stderr)
        return 1

    # Component settings.
    dconf_file = HERE / "material-gnome-blur.dconf"
    subprocess.run(
        ["dconf", "load", "/org/gnome/shell/extensions/blur-my-shell/"],
        stdin=dconf_file.open("rb"),
        check=True,
    )

    # Add a useful GTK starter set without discarding apps the user already
    # selected in Blur My Shell preferences.
    applications = get_settings("applications")
    current_whitelist = applications.get_strv("whitelist")
    merged_whitelist = list(dict.fromkeys(
        [*current_whitelist, *DEFAULT_APPLICATIONS]
    ))
    if merged_whitelist != current_whitelist:
        applications.set_strv("whitelist", merged_whitelist)

    print("Applied Material GNOME Blur My Shell preset.")
    print("Pipelines added: material_gnome_overview, material_gnome_shell")
    print("Undo with: ./apply-blur-preset.py --restore")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
