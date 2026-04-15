# Krita KRA Importer

Import Krita `.kra` / `.krz` files into Blender as image planes.

This addon is built for a 2D-to-3D workflow where Krita remains the source of truth and Blender is used for layout, compositing, sprite setup, and lightweight animation playback.

## Features

- Import a whole Krita document as a single plane
- Import Krita layers through the official Krita layer export tool
- Import a Krita animation as a Blender image sequence on one plane
- Optional emission material setup
- Optional shadow casting toggle
- Manual `Reload KRA` button in the 3D View sidebar
- Per-import settings are remembered for reload

## Requirements

- Blender 4.2 or newer
- Krita installed locally
- Krita Python support enabled
- Krita official layer export tool enabled for per-layer import

## Setup

1. Install the addon in Blender
2. Open the addon preferences
3. Set the path to `krita.exe` or `kritarunner.exe`

## Import Modes

### Use Visible Merge

Imports Krita's visible merged result as a single plane.

### Per Layer

Uses Krita to export layers, then creates one plane per exported layer.

Options:

- `Merge Layer Groups`
- `Import Hidden Layers`
- `Layer Spacing`

### Animation Sequence

Renders the whole Krita animation into a PNG sequence and assigns it to one plane in Blender.

Options:

- `Use Krita Frame Range`
- `Start Frame`
- `End Frame`
- `Frame Hold`
- `Sequence Start`
- `Loop`

Notes:

- Animation sequence import currently works with `Pack Images` disabled
- `Frame Hold` lets each exported Krita frame stay visible for multiple Blender frames

## Reload Workflow

After import:

1. Select any object created by this addon
2. Open the `KRA Import` tab in the 3D View sidebar
3. Click `Reload KRA`

Reload updates the current import using the remembered source file and import settings.
