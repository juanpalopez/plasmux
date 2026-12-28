# plasmux brand

One drop, three panes, one pane lit. The drop links plasmux to Blood, the cuts are a split terminal, and the lit pane is the active one. Plasma, the straw-coloured part of blood that carries everything else, gives the brand its yellow.

| Colour | Hex | Use |
|---|---|---|
| Plasma | `#F4C54A` | Main ground, lit pane, active border, status bar |
| Clot | `#2B0610` | Text, dark ground |
| Blood | `#DC1F3A` | The drop, alerts. Same red as blood-lang.org |
| Serum | `#FFF3CC` | Text on dark |

- Write the name in lowercase in the logo.
- On a dark or white ground the drop is Blood with a Plasma pane. On Plasma it is Clot with a Blood pane.
- Do not set small text in Blood on Clot or on Plasma. The contrast is too low.
- Text on Blood is white. Serum on Blood is just under the 4.5:1 contrast that small text needs.
- Name and headlines: Bricolage Grotesque, condensed (width 75), weight 800. Everything else: Martian Mono. Both are open-licensed Google Fonts. The logo files are outlined and need neither.

## Themes

Each theme is named after a real blood colour. The colours are in `themes.json`, where `accent` is the active pane and status bar, `alert` marks an agent that needs you, and `onAccent` and `onAlert` are the text colours on top of them. The program does not read these yet.

| Theme | Colour | Why |
|---|---|---|
| Plasma (default) | Yellow on dark red | Human plasma is pale yellow |
| Artery | Bright red | Human blood brightens when it picks up oxygen |
| Horseshoe | Blue | Horseshoe crab blood carries oxygen with copper |
| Skink | Green | Some New Guinea skinks have green blood, from a bile pigment |
| Peanut worm | Violet | Peanut worms carry oxygen with a purple pigment |
| Icefish | Pale, the light theme | Antarctic icefish have no haemoglobin |

Text, muted text and the text on alerts reach at least 4.5:1 contrast in every theme. In Plasma, use the alert colour as a fill only, not as text.

Sources: [Smithsonian](https://www.smithsonianmag.com/science-nature/the-bloody-palette-of-the-animal-kingdom-goes-far-beyond-red-these-creatures-have-blood-that-runs-a-chilling-blue-bright-green-or-milky-white-180989752) and [National Geographic](https://www.nationalgeographic.com/animals/article/animal-blood-comes-in-a-rainbow-of-colors).

## Files

| File | Use |
|---|---|
| `readme-banner.svg`, `.png` | Top of the README |
| `social-preview.png` | GitHub social preview, 1280x640 |
| `lockup-on-light.svg`, `lockup-on-dark.svg`, `lockup-on-plasma.svg` | Mark and name |
| `mark.svg`, `mark-on-plasma.svg`, `mark-mono.svg` | Mark alone |
| `wordmark.svg` | Name alone, takes the text colour |
| `icon.svg`, `icon-*.png` | App icon, avatar |
| `favicon.svg`, `favicon.ico` | 32px and below, with wider cuts |
| `splash.ans`, `splash.txt` | Start-up drop for the terminal, truecolor and plain |
| `themes.json` | The six terminal themes |
| `tokens.json` | Colours and terminal theme |
