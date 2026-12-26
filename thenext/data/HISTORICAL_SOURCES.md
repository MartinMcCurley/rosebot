# Historical striker references

The [reference file](legends.historical.json) includes seven young forwards. Each entry names the edition, age and source. The potential tiers are Rosebot scouting choices. The original databases supply the attribute values. Their authors evaluated players at different times and with different game models.

| Player | Club and age in the reference | Evidence | Mapped outfield attributes |
| --- | --- | --- | ---: |
| Ally McCoist | Rangers, 21 | CM 01/02 community reconstruction of 1984/85 | 31 of 36 |
| Mark Hughes | Manchester United, 20 | Same 1984/85 database | 31 of 36 |
| Marco van Basten | Ajax, 19 | Same 1984/85 database | 31 of 36 |
| Ronaldo Nazário | PSV Eindhoven, 17 | TheMadScientistFM's 1994/95 reconstruction in an FM24 save | 36 of 36 |
| Wayne Rooney | Everton, 17 | CM 03/04 v4.1.5 profile screen, 13 July 2003 | 27 of 36 |
| Fernando Torres | Atlético Madrid, 19 | CM 03/04 v4.1.5 profile screen, 13 July 2003 | 27 of 36 |
| Romelu Lukaku | West Bromwich Albion, 19 | FM13 patch 13.3 profile screen, start of 2012/13 | 33 of 36 |

## McCoist and his contemporaries

Cam F and the Retro Update Team's 1984/85 roster places McCoist at Rangers, Hughes at Manchester United and Van Basten at Ajax. The season-opening ages use 1 July 1984 and each database date of birth. McCoist was born on 24 September 1962. This reference captures his early Rangers career. His teenage spell at St Johnstone has documented goals but no comparable attribute sheet in this collection. [Retro Update Team release thread](https://champman0102.co.uk/viewtopic.php?t=5042) · [Coalizão CM archive index](https://www.coalizaocm.com.br/dbs-para-jogar) · [Scottish Sports Hall of Fame](https://sshf.sportscotland.org.uk/inductees/ally-mccoist-mbe/)

The inputs come from the CM 01/02 pre-game database. McCoist has 20 for Finishing, Anticipation and Movement. Hughes has 20 for Strength and Stamina. Van Basten has 19 for Technique and 20 for Finishing. These are the community researchers' editor values. CM can transform intrinsic attributes when creating a save. Comparing these values with displayed FM27 ratings introduces an edition difference. [CM record layout](https://github.com/nckstwrt/CM0102Patcher/blob/e50f073b009868205b1ea0efc66885fcd3ebd403/SaveChanger/Structures.cs) · [Documented editor-to-game distinction](https://github.com/Skallerup/cm0102-reborn/blob/28b71c5a8c2d684d18ddb094a2e7b97dabe44c23/src/game/data/cm0102.ts#L226-L255)

To reproduce, use the linked `CM_84-85.rar` archive, SHA-256 `5f49935892a65b6fb43907170b6f63d98dfa4a8376de78599c576f49dfc781e2`. Both data directories contain the same `staff.dat`, SHA-256 `11dab48f05604b163bb58f5b0e6a4979e1b7be1d222476822383f055c4ab4456`. The staff and player row IDs are 23327/8277 for McCoist, 22787/7740 for Hughes and 54591/38833 for Van Basten. Determination comes from the staff row. Movement maps to Off the Ball. The remaining retained names are direct equivalents, including PlayerPace and Pace. The file omits unidentified attributes, Jumping and ThrowIns. [Exact archive used](https://www.mediafire.com/file/5hc2gymvmd6wb4b/CM_84-85.rar/file)

## Ronaldo at PSV

TheMadScientistFM published a starting save for the 1994/95 season on the FM24 24.3.0 database. The save metadata records 17 July 2023, and the dated record for Ronaldo Luís Nazário de Lima gives 18 September 2005. The reconstruction moves the calendar 29 years forward, preserving age 17. Rosebot uses the recorded 36 outfield attributes. They reflect this author's reconstruction and the particular published save. The PA floor of 180 is the project's eligibility rule. [Creator's release](https://themadscientistfm.wixsite.com/website/1994-95-db-for-fm24) · [Exact starting save](https://www.mediafire.com/file/3pw391tzqh1dpri/The_1994_95_DB.fm/file)

The save SHA-256 is `1ea3aa04da21fa8030d96d5c1e968c0b81735977432cfc6d8cd8d765b89cf5df`. In its decompressed main data block the unique full name starts at byte 96,793,240. The preceding ratings record starts at 96,792,440 and resolves to team 810, PSV Eindhoven, natural position ST, height 183 cm. Both Dribbling and Finishing have raw value 78, displayed as 16. The conversion rounds raw values divided by five to the nearest integer and clamps to 1–20. [FM24 save field reader](https://github.com/nottatdat/fm-data/blob/master/fm24/save/parse_save.py) · [FM24 display conversion](https://github.com/YanivGabay/fm-open-scout/blob/v0.2.0/fm_save_parser/src/players.rs)

## Profile-screen transcriptions

Rooney and Torres use the original in-game screens captured by the CM 03/04 archive. The archive also publishes table estimates which can differ from the displayed numbers. The values in the reference file follow the screen. The CM figures for Creativity, Influence, Set Pieces and Jumping are left out. The screen does not show First Touch, Composure or Concentration. [Rooney screen](https://screenshots.cm0304.co.uk/5108390.webp) · [Torres screen](https://screenshots.cm0304.co.uk/821112.webp) · [Archive methodology](https://cm0304.co.uk/about/)

Lukaku uses the opening West Brom profile from the Football Manager Story article published on 8 March 2013. The screenshot identifies him as a striker on loan from Chelsea and shows his age and date of birth. Creativity, Influence and Jumping are omitted. His later simulated career in the same article supplies no data to the reference. [Initial screenshot](https://footballmanagerstory.com/wp-content/uploads/uploadscout/2013/03/romelu-lukaku-fm-2013-initial-profile_17.5m.png) · [Article and patch details](https://footballmanagerstory.com/fm-2013-player-profile-romelu-lukaku/)
