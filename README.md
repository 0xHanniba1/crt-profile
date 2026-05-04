# crt-profile

Generate a CRT-terminal-style animated profile GIF for your GitHub README.

<p align="center">
  <img src="./examples/preview.gif" alt="preview" width="700" />
</p>

A pixel-dot phosphor portrait, an ANSI-style info card, and a soft scan band that paints down the screen and resets. All from a single YAML config.

## Quickstart

```bash
git clone https://github.com/0xHanniba1/crt-profile.git
cd crt-profile
pip install -r requirements.txt

cp profile.example.yaml profile.yaml
# edit profile.yaml — name, avatar, languages, etc.
python build.py profile.yaml
```

Generates `profile.gif`. Drop the file into your repo and reference it in your `username/username` profile README:

```html
<p align="center">
  <img width="800" src="https://raw.githubusercontent.com/<you>/<you>/main/assets/profile.gif" />
</p>
```

> **Tip:** GitHub's image proxy (Camo) caches aggressively. Pin the URL to a commit SHA (`/<sha>/assets/profile.gif`) to bust the cache when you regenerate the GIF.

## Configuration

`profile.example.yaml` documents every option. Highlights:

| Section          | Key                  | Notes                                                                |
|------------------|----------------------|----------------------------------------------------------------------|
| `card.fields`    | list of `[label, value]` | Empty `label` makes a continuation row aligned under the values column. |
| `portrait`       | `grid_w`, `cell_size` | Higher `grid_w` = more detail. `cell_size` is screen pixels per dot. |
| `portrait`       | `shape: dots`         | `dots` = phosphor mask; `squares` = full pixel blocks.                |
| `animation`      | `band_sigma`          | `0` = hard 1px line. `~3` = soft ~10px band. `~6` = soft ~20px band.  |
| `animation`      | `uniform_stutter`     | `true` = tick-tock motion; `false` = smooth scan.                    |
| `colors`         | `background`, `green_bright` | RGB tuples. Try amber `[255, 191, 0]` or blue `[100, 200, 255]` for variants. |
| `font`           | `path`                | Any monospace TTF/TTC. Defaults to macOS Menlo.                      |

## How it works

1. Avatar is loaded, grayscaled, optionally inverted, and downscaled to a `grid_w × N` grid.
2. Each grid cell becomes a phosphor-colored dot (or square) on a transparent canvas.
3. The card text is auto-formatted to a width determined by your fields.
4. Frames are composed with: base scene → glow blur → scanline overlay → soft scan band → blinking cursor.
5. PIL writes a per-frame-duration GIF (short scan frames + a long hold frame), heavily quantized.

## Tips for good output

- **Bold-contrast avatars work best.** Line-art chibi, anime portraits, or high-contrast photos shine. Smooth gradients flatten out at low `grid_w`.
- **Try inverting.** If the subject is dark on a light background, `invert: true` makes the subject glow as phosphor; otherwise turn it off.
- **Pin the URL to a commit SHA in your README** so GitHub serves the latest GIF instantly. With a query param like `?v=2`, Camo can sometimes still hit the old cache.

## License

MIT — do whatever you want, attribution appreciated.
