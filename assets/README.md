# Assets

ReadingLand ships its production art and audio here, stored in Git LFS:

```bash
git lfs install && git lfs pull
```

- `images/characters/<id>/portrait.png` — mascots (`Mascot` widget)
- `images/backgrounds/bg_<land>.png` — per-land painted backgrounds (`BaseScreen`)
- `images/lands/land_<land>.png` — cut-out lands on the map
- `images/sky/wool_*.png` — felted clouds
- `images/cards/icon_<name>.png` — plush picture cutouts
- `images/cards/story_<book>_p<n>.png` — storybook page illustrations (Stage 6)
- `images/ui/` — app icon, presplash, felt cards, pills and round buttons
- `images/effects/balloon.png` — celebration balloon
- `audio/voice/mabel/<key>.mp3` — recorded narrator lines (`core/audio.py`)
- `audio/sfx/`, `audio/music/` — sound effects and the theme tune
- `source-art/` — raw originals, kept out of the packaged app

`scripts/prepare_art.py` and `scripts/prepare_audio.py` rebuild the derived
files from the originals.

Full bill of materials & specs: [`../docs/06_asset_list.md`](../docs/06_asset_list.md).
Audio specifics: [`../docs/08_audio_requirements.md`](../docs/08_audio_requirements.md).

## Folder layout
```
assets/
├── images/
│   ├── characters/<id>/      idle, happy, encourage, point, talk, celebrate
│   ├── backgrounds/          per-land parallax + clouds
│   ├── ui/                   app_icon, presplash, star, lock, speaker, chest…
│   ├── cards/                content pictures: <item_id>.png
│   ├── stories/<story_id>/   p1.png, p2.png … + tappable cutouts
│   └── effects/              confetti, bubble, balloon, star_spark (optional)
├── audio/
│   ├── voice/<voice_pack>/   <key>.ogg  (e.g. A.ogg, cat.ogg, greet.ogg)
│   ├── sfx/                  tap, pop, correct, wrong, chest, page, locked…
│   └── music/                theme, stage1…stage6, celebrate
└── fonts/                    rounded kids display font + color-emoji font
```

## Lookup rules (how the app finds files)
| Call | Path searched |
|------|---------------|
| `AudioManager.narrate(text, key="A")` | `audio/voice/<pack>/A.{ogg,mp3,wav}` |
| `AudioManager.play_sfx("correct")` | `audio/sfx/correct.{ogg,wav,mp3}` |
| `AudioManager.play_music("theme")` | `audio/music/theme.{ogg,mp3}` |
| content picture | `images/cards/<item_id>.png` |

**Convention:** a content item's `id` == its asset file stem. Match the `id` in
`readingland/content/*.json` and the asset wires itself up.

## Art style (keep cohesive)
Rounded, chunky cartoon; soft shadows; big friendly eyes; the `config.PALETTE`
colors; no thin lines or dense detail. Export ≤ 2048px, PNG w/ transparency for
sprites; OGG Vorbis ~96–128 kbps for audio. Everything is bundled for **offline**
use (`buildozer.spec`).

> `.gitkeep` files keep the empty subfolders in version control until real assets
> land.
