# Softly Stated autoclip

Maakt van een ruwe talking-head video automatisch een advertentieklare clip voor Meta:

1. **Knipt stiltes eruit** op basis van gesproken woorden (Whisper), korte pauzes onder 0,3 s blijven staan.
2. **Maakt twee formaten**: 9:16 voor Reels/Stories en 4:5 voor Feed.
3. **Brandt ondertitels in**: max. 3 woorden per blok, Tanker, wit met donkere rand, het uitgesproken woord in fraîche pêche (#F7A88A).

Gratis, draait volledig lokaal (geen upload).

## Installatie (eenmalig, Mac)

```bash
./setup.sh
```

## Gebruik

```bash
python3 autoclip.py video.mov --fix fixes.txt
```

Levert `video_9x16.mp4` en `video_4x5.mp4` op. Opties:

| Optie | Standaard | Betekenis |
|---|---|---|
| `--format` | `alle` | `alle`, `9x16`, `4x5` of `origineel` |
| `--font` | `Tanker` | lettertype (moet in `fonts/` staan) |
| `--fix` | geen | correctielijst, zie `fixes.txt` |
| `--model` | `small` | Whisper-model (`medium` = nauwkeuriger, trager) |
| `--lang` | `nl` | taal van de spreker |

## Instellingen en waarom (Meta-specs, november 2026)

- **Safe zone 9:16**: bovenste 14%, onderste 35% en 6% aan elke zijkant worden door Meta-interface afgedekt; ondertitels staan daarom op 36% van onderen. Bron: evolveamz.com/meta-video-ad-specs-2026, adsuploader.com/blog/meta-ads-aspect-ratios (verwijzen naar Meta Ads Guide).
- **Safe zone Feed**: ~10% rondom vrijhouden. Bron: adkit.so/tools/safe-zones/facebook.
- **Resolutie**: Meta adviseert 1440x2560 voor Reels/Stories; de tool doet dat automatisch als de bron verticaal en scherp genoeg is, anders 1080x1920.
- **Filmen**: altijd verticaal (bij voorkeur 4K). Liggend bijsnijden levert maar ~600 px breedte op.
- **Muziek**: geen gelicentieerde muziek in Reels-ads; eigen audio of Meta Sound Collection.
- **Leesbaarheid**: BBC-richtlijn 160-180 woorden/minuut; blokken van 3 woorden blijven ruim lang genoeg staan.
- **Ondertitelstijl** (font, kleur, grootte) is een eigen keuze, niet onderbouwd door Meta-onderzoek: testen via A/B.

## Instellingen in de code

Bovenaan `autoclip.py`: `GAP_KEEP`, `PAD`, `MAX_WORDS`, `HIGHLIGHT`. Positie en grootte van ondertitels: functie `build_ass`.
