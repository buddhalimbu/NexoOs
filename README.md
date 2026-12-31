# NexoOs
## Liquid Glass 27 (HyperOS theme)

A HyperOS theme in a clear "liquid glass" style: thin bright glass edges, vivid glossy icons,
a glass clock widget, a glass lock screen clock and an ocean and black sand wallpaper. All
artwork is original and drawn by code (no Apple artwork, logos or fonts).

> Not tested on a phone yet. The files follow the layout and names of real, public HyperOS 2/3
> theme packages, and the build checks every XML file and nine-patch, but how each part looks
> depends on your phone and HyperOS version.

### Download

| File | For |
| --- | --- |
| [`dist/LiquidGlass27.mtz`](dist/LiquidGlass27.mtz) | HyperOS 3 (uiVersion 17, adapter 3.3) |
| [`dist/LiquidGlass27_HyperOS2.mtz`](dist/LiquidGlass27_HyperOS2.mtz) | HyperOS 2 (uiVersion 16, adapter 2.1) |
| [`dist/LiquidGlass27_flat.mtz`](dist/LiquidGlass27_flat.mtz) | same theme as one flat zip (Theme Editor layout); try it if the phone refuses the first one |

HyperOS 1 needs other version numbers that I couldn't confirm, so there is no HyperOS 1 file.

**Install:** copy the `.mtz` to the phone, open it from the file manager with the **Themes** app,
then tap **Apply**. Some phones put a third-party theme back to the default after a
while; tools such as theme appliers exist for that, but I haven't tested them.

### What is themed

- **Icons** (`icons/`): 34 glossy glass designs on 54 HyperOS package names (Phone, Messages,
  Contacts, Camera, Gallery, Settings, Browser, Clock, Calendar, Music, Weather, Notes, Files,
  Mail, Calculator, Themes, Security, Recorder, Compass, Scanner, Mi Video, Mi Remote, FM Radio,
  Downloads, Services and feedback, Feedback, Game Turbo, Mi Home, Mi Mover, GetApps, Mi Store,
  Community, Mi Fitness, Top Island). Every other app gets `icon_mask` + `icon_background` +
  `icon_border` + `icon_pattern`: its own icon cut to the squircle on a clear glass tile with a
  bright rim and top-left glint. Google, Meta and other brand apps keep their own logos.
- **Home** (`com.miui.home`): glass search bar (nine-patch), white icon labels, red badges.
- **Clock widget** (`clock_2x4`): curved clear-glass 2x4 widget with time, date, temperature
  and city (from the weather app); tap opens Clock.
- **Lock screen** (`lockscreen/advance/manifest.xml`, MAML): big white glass clock with a bright
  top edge, date, glass weather pill, glass torch and camera buttons, swipe up to unlock. The
  top of the file has easy settings (`clockAlpha`, `edgeAlpha`, `glassAlpha`); replace
  `art/bg.jpg` to change the lock wallpaper.
- **Notifications** (`com.android.systemui`): smoky glass cards with thin bright edges and white
  text (`notification_heads_up_bg.9.png`, `notification_item_bg.9.png`), cyan progress and buttons.
- **Control Center** (`miui.systemui.plugin`): clear glass Wi-Fi/data tiles, cyan-white "on"
  tiles, cyan-white brightness and volume fill, white text.
- **Settings** (`com.android.settings`): softly blurred ocean background, clear glass group
  cards, glass search pill, white text, cyan switches.
- **System accent** (`framework-res`, day and night): cyan `#4CC9F0`.
- **Wallpaper**: home and lock, 1080 x 2400.

### What HyperOS can't do, so isn't in the theme

- **Live glass:** HyperOS themes are still images and colours. The glass can't blur or bend
  what's behind it live, so the glass parts are semi-transparent images over HyperOS's own blur.
- **Layout:** Control Center tile layout, slider shape and the lock screen notification list are
  HyperOS's own; the theme only changes their images and colours.
- **Not included** because I couldn't confirm the file or value names from real HyperOS themes:
  dock tray, expanded folder background, unread badge image, dynamic Calendar/Clock/Weather
  icons, translucent dialogs and toasts, Settings row icons. (Calendar's themed icon shows no
  date number, because a themed icon can't follow the date.)
- **Global ROMs:** on many Global phones Phone and Messages are Google Phone and Google Messages.
  Those keep Google's icons and their own screens; the theme can't restyle them. The Global
  browser and file manager (`com.mi.globalbrowser`, `com.mi.android.globalFileexplorer`) are
  covered. Some regions limit importing themes from files.

### Folder tree

```
theme/LiquidGlass27/            theme source (generated)
  description.xml
  icons/            transform_config.xml, res/drawable-xxhdpi/*.png
  com.miui.home/    theme_values.xml, theme_fallback.xml, res/drawable-xxhdpi/bg_search_bar_light.9.png
  clock_2x4/        manifest.xml, description.xml, bg.png
  lockscreen/       description.xml, advance/manifest.xml, advance/main.xml, advance/art/*
  com.android.systemui/   theme_values.xml, theme_fallback.xml, res/drawable-xxhdpi/*.9.png
  miui.systemui.plugin/   theme_values.xml, theme_fallback.xml, res/drawable-xxhdpi/*.9.png
  com.android.settings/   theme_values.xml, theme_fallback.xml, res/drawable-xxhdpi/*.9.png
  framework-res/          theme_values.xml, nightmode/theme_values.xml
  wallpaper/        default_wallpaper.jpg, default_lock_wallpaper.jpg
  preview/          preview_home_0.jpg, preview_lockscreen_0.jpg, preview_icons_0.jpg
dist/               packed .mtz files
samples/            the sample screens you approved
tools/
  generate_assets.py   renders every asset, writes all XML/MAML, packs and checks the .mtz
  render_samples.py    draws the sample screens
  fonts/README.md      the two fonts the scripts need
```

### Rebuild

```
pip install -r tools/requirements.txt
python3 tools/generate_assets.py                    # theme/ + dist/, then checks
python3 tools/generate_assets.py --wallpaper my.jpg # your own 1080x2400 wallpaper
python3 tools/render_samples.py                     # sample screens into samples/
```

Easy settings at the top of the builder part of `generate_assets.py`: `GLASS_TINT` (0.04 very
clear to 0.30 milky), `GLASS_SMOKE` (notification card darkness), `ACCENT`, `ACCENT_SOFT`,
`THEME_NAME`, `AUTHOR`, `VERSION`. The build prints a check of both packages: every XML parses,
every nine-patch has one unbroken black guide on each side and clear corners, every nested part
opens.
