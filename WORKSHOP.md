# Steam Workshop upload: Kyotram (Randen)

## What to type in the upload screen

**Title**

    Kyotram (Keifuku Randen Mobo 1)

**Tags:** Tram, Vehicle (taken from mod.lua; tick them if the game asks)

**Description** (copy everything between the lines; Steam uses [b] and [list] tags for bold and bullets)

----
[b]KYOTRAM, the purple tram of the Keifuku Randen line in Kyoto[/b]

The KYOTRAM (Mobo 1 type) is the modern single-car tram that runs on the Arashiyama line of the Keifuku Electric Railroad ("Randen") in Kyoto, Japan. This mod brings it to Transport Fever 2.

[b]Features[/b]
[list]
[*]Buy a single car or a coupled 2-car set (one entry in the depot, choose 1 or 2 cars)
[*]Body colour follows the in-game vehicle/line colour (purple by default)
[*]Animated passenger doors (4 double doors per car)
[*]Headlights, tail lights, brake lights and turn signals
[*]Simple interior with seats and poles
[*]3 levels of detail for good performance
[/list]

[b]In-game data[/b]
[list]
[*]Available from 2025 (never retired)
[*]Max speed: 70 km/h (the real tram runs at 40 km/h; raised to match vanilla trams)
[*]Capacity: 19 passengers per car, 38 for the 2-car set
[*]Price: $500k per car, running cost $83k per year
[*]Length: 15 m per car, standard gauge
[/list]

[b]Real vehicle[/b]
Length 15,000 mm, width 2,640 mm, 77 passengers (24 seated).

Model built in Blender. Feedback and bug reports welcome in the comments.
----

## Steps

1. Close Transport Fever 2 if it is running.
2. Make sure the folder `kyotram_randen_1` is inside the staging area:
   `C:\Program Files (x86)\Steam\userdata\144517922\1066780\local\staging_area\kyotram_randen_1`
   It must contain `mod.lua`, `image_00.tga`, `workshop_preview.jpg` and the `res` folder.
3. Start Transport Fever 2 and open Mod Browser > Publish.
4. Choose `Kyotram (Randen)` in the list. Title, short description and tag come from mod.lua; only the Change note is editable (e.g. `First release`). Platform: Steam Workshop. Click Publish.
5. Steam opens the new Workshop page. Use "Edit title & description" to paste the long description above, and set Visibility (Hidden first, Public after testing).

## Later updates

After the first upload the game writes `workshop_fileid.txt` into the staging folder; it links the folder to the Workshop item (your industry_supply_links_1 mod has one too). Keep that file. For an update, replace the other files in the staging folder, start the game, pick the mod in the same publish screen and publish again; it updates the existing item. Raise `minorVersion` in mod.lua for each update.

## Note

Once you have subscribed to your own Workshop item, remove the manual copy from `Transport Fever 2\mods\kyotram_randen_1`, otherwise the game sees the mod twice.
