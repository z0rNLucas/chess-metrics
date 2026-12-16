# Board sounds

All files are served from this folder (`/static/sounds/`); nothing is loaded from a CDN
at runtime. Every name exists as `.mp3` and `.ogg`; the page tries mp3 first and falls
back to ogg on its own. All files were peak-normalized to -1 dBFS, 44.1 kHz.

## From `chess_sounds.mp4` (own material, used with the owner's permission)

| File | Source |
| --- | --- |
| `move` | clip at 1.25–1.34 s |
| `capture` | clip at 3.23–3.35 s |
| `castle` | clips at 4.72–4.82 s and 6.28–6.38 s joined with a 110 ms gap |
| `promote` | clip at 6.47–7.00 s |

The video holds five wooden clicks only, so the remaining events use the free Lichess set.

## From the Lichess `sfx` set

Author Enigmahack, AGPLv3+ (listed under the **free** exceptions in the lila
`COPYING.md`). Origin: <https://github.com/lichess-org/lila/tree/master/public/sound/sfx>.
The `standard` set is **not** used: `COPYING.md` lists it as a non-free exception.

| File | Lichess file |
| --- | --- |
| `check` | `Check` |
| `game-end` | `Victory` |
| `game-start` | `GenericNotify` |
| `correct` | `GenericNotify` |
| `wrong` | `Defeat` |
| `tick` | `LowTime` |
| `illegal` | `Berserk` |

`sfx/Error.*` and `sfx/Confirmation.*` are symlinks to the non-free `standard` set,
so they are not used; the illegal move plays `Berserk`, a real file of the `sfx` set.
