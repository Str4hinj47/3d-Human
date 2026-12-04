# Sound effects — credits & license

All sound effects in this folder are real recordings from open-licensed packs, pulled from GitHub. Every file was trimmed,
high-passed, peak-normalized and re-encoded offline (mono 44.1 kHz; an Ogg Vorbis file plus an MP3 twin for Safari/iOS). Audio content is otherwise unmodified.
Files are named `purpose_n.*` (see `SAMPLES` in `js/audio.js` for which game event plays which pool).

## Sources & licenses

1. **Oculus Audio Pack 01** by Oculus VR, LLC — **CC BY 4.0** (attribution required, commercial use allowed). Mirror:
   https://github.com/facebookincubator/Meta-open-sound (`corpora/oculus-audio-pack`). Required credit:

   > "Oculus Audio Pack 01" by Oculus VR, LLC (https://developers.meta.com/vr/downloads/package/oculus-audio-pack-1/), licensed under CC BY 4.0.
   > Files renamed to the UCS naming convention; OGG previews transcoded from the original WAVs.

2. **RPG Sound Pack** by artisticdude — **CC0 1.0** (https://opengameart.org/content/rpg-sound-pack).
3. **Battle Sound Effects** by Ogrebane — **CC0 1.0** (https://opengameart.org/content/battle-sound-effects).
   (2 and 3 via the mirror https://github.com/Mcamento8/open-game-sfx-index, which verifies the CC0 badge of each OpenGameArt page.)
4. **CC0 sound packs by rubberduck** — RPG, SFX100, SFX100 V2, Wood & Metal, Bang, Breaking & Falling, Water/Splash/Slime — **CC0 1.0**
   (https://opengameart.org, author *rubberduck*; via the mirror https://github.com/EternityForest/Free-SFX).
5. **Kenney** game asset packs — *Impact Sounds*, *Sci-Fi Sounds*, *Digital Audio*, *UI Audio*, *Casino Audio*, *RPG Audio*, *Jingle Sounds* — **CC0 1.0**
   (https://www.kenney.nl, via https://github.com/ismetcabbar9-oss/kenney-audio-assets and https://github.com/Boyquotes/kenney-*-sounds-for-godot).

Still synthesized at runtime (`js/audio.js`, no license concerns): low-HP heartbeat, the music loop, and the fallback/under-layer synth for every event.

## File → source

### Oculus Audio Pack 01 (CC BY 4.0)

| File | Original |
|---|---|
| anvil_1 | `METLImpt_HammerAnvil_OS_01.ogg` |
| belltree_up_1 | `UIMisc_BelltreeUp_OS_01.ogg` |
| bones_1 | `GOREBone_BonesBreaking_OS_01.ogg` |
| clash_1 | `WEAPSwrd_SwordClash_OS_01.ogg` |
| coin_drop_1 | `OBJCoin_CoinDrop_OS_01.ogg` |
| drawer_1 | `DRWRWood_DrawerOpen_OS_01.ogg` |
| kick_1 | `FGHTImpt_Kick_OS_01.ogg` |
| kick_2 | `FGHTImpt_Kick_OS_02.ogg` |
| laser_1 | `LASRGun_LaserShootUI_OS_01.ogg` |
| loss_1 | `MUSCStngr_LossOrchestral_OS_01.ogg` |
| lvl_mallet_1 | `MUSCStngr_LevelUpMallet_OS_01.ogg` |
| lvl_orch_1 | `MUSCStngr_LevelUpOrchestral_OS_01.ogg` |
| metal_hit_1 | `METLImpt_MetalHitSurface_OS_01.ogg` |
| metal_hit_2 | `METLImpt_MetalHitSurface_OS_02.ogg` |
| metal_hit_3 | `METLImpt_MetalHitSurface_OS_03.ogg` |
| metal_hit_5 | `METLImpt_MetalHitSurface_OS_05.ogg` |
| powerup_1 | `UIMisc_Powerup_OS_01.ogg` |
| powerup_2 | `UIMisc_Powerup_OS_02.ogg` |
| punch_1 | `FGHTImpt_PunchRegular_OS_01.ogg` |
| punch_2 | `FGHTImpt_PunchRegular_OS_02.ogg` |
| punch_3 | `FGHTImpt_PunchRegular_OS_03.ogg` |
| punch_4 | `FGHTImpt_PunchRegular_OS_04.ogg` |
| punch_hard_1 | `FGHTImpt_PunchHarder_OS_01.ogg` |
| punch_hard_2 | `FGHTImpt_PunchHarder_OS_02.ogg` |
| punch_hardst_1 | `FGHTImpt_PunchHardest_OS_01.ogg` |
| roar_1 | `CREAMnstr_CreatureCreepy_OS_01.ogg` |
| roar_2 | `CREAMnstr_CreatureCreepy_OS_02.ogg` |
| roar_rev_1 | `CREAMnstr_CreatureCreepyReverb_OS_01.ogg` |
| skull_1 | `GOREBone_SkullCracking_OS_01.ogg` |
| spell_1 | `MAGSpel_MagicSpell_OS_01.ogg` |
| squish_1 | `GORESqsh_BloodSquishSlimy_OS_01.ogg` |
| squish_2 | `GORESqsh_BloodSquishSlimy_OS_02.ogg` |
| squish_3 | `GORESqsh_BloodSquishSlimy_OS_03.ogg` |
| strings_1 | `MUSCStr_StringsCreepy_OS_01.ogg` |
| swoosh_1 | `SWSH_Swoosh_OS_01.ogg` |
| swoosh_2 | `SWSH_Swoosh_OS_02.ogg` |
| swoosh_3 | `SWSH_Swoosh_OS_03.ogg` |
| sword_hit_1 | `WEAPSwrd_Sword_OS_01.ogg` |
| sword_hit_2 | `WEAPSwrd_Sword_OS_02.ogg` |
| unlock_1 | `MECHLock_DoorUnlockKey_OS_01.ogg` |
| victory_1 | `MUSCStngr_VictoryOrchestral_OS_01.ogg` |
| whoosh_m_1 | `WHSH_WhooshMedium_OS_01.ogg` |
| whoosh_s_1 | `WHSH_WhooshSmall_OS_01.ogg` |
| whoosh_s_2 | `WHSH_WhooshSmall_OS_02.ogg` |
| whoosh_s_3 | `WHSH_WhooshSmall_OS_03.ogg` |

### artisticdude – RPG Sound Pack (CC0)

| File | Original |
|---|---|
| armor_1 | `armor-light.wav` |
| bottle_1 | `bottle.wav` |
| bubble_1 | `bubble.wav` |
| bubble_2 | `bubble2.wav` |
| bubble_3 | `bubble3.wav` |
| chainmail_1 | `chainmail1.wav` |
| cloth_1 | `cloth.wav` |
| coin_rpg_1 | `coin.wav` |
| coin_rpg_2 | `coin2.wav` |
| coin_rpg_3 | `coin3.wav` |
| magic_1 | `magic1.wav` |
| metal_ring_1 | `metal-ringing.wav` |
| slime_1 | `slime1.wav` |
| slime_2 | `slime2.wav` |
| slime_3 | `slime3.wav` |
| slime_5 | `slime5.wav` |
| swing_1 | `swing.wav` |
| swing_2 | `swing2.wav` |
| swing_3 | `swing3.wav` |
| unsheathe_1 | `sword-unsheathe.wav` |
| unsheathe_3 | `sword-unsheathe3.wav` |
| unsheathe_5 | `sword-unsheathe5.wav` |

### Ogrebane – Battle SFX (CC0)

| File | Original |
|---|---|
| bow_1 | `Bow.wav` |
| swish_1 | `swish_2.wav` |
| swish_3 | `swish_4.wav` |

### rubberduck – CC0 (OpenGameArt)

| File | Original |
|---|---|
| blade_1 | `blade_01.opus` |
| blade_2 | `blade_02.opus` |
| cannon_1 | `cannon_01.opus` |
| creature_roar_1 | `creature_roar_01.opus` |
| creature_roar_3 | `creature_roar_03.opus` |
| door_open_1 | `door_open_01.opus` |
| explosion_1 | `explosion.opus` |
| fire_1 | `spell_fire_01.opus` |
| fire_2 | `spell_fire_02.opus` |
| fire_3 | `spell_fire_03.opus` |
| fire_5 | `spell_fire_05.opus` |
| fire_7 | `spell_fire_07.opus` |
| item_coins_1 | `item_coins_01.opus` |
| item_gem_1 | `item_gem_01.opus` |
| item_gem_4 | `item_gem_04.opus` |
| rd_lock_open_1 | `sfx100v2_lock_open_01.opus` |
| rd_slime_1 | `slime_01.opus` |
| rpg_book_1 | `book_01.opus` |
| rpg_book_2 | `book_02.opus` |
| rpg_spell_1 | `spell_01.opus` |
| rpg_spell_2 | `spell_02.opus` |
| thunder_3 | `sfx100v2_thunder_01.opus` |

### Kenney (CC0)

| File | Pack | Original |
|---|---|---|
| alarm_2 | Digital Audio | `phaseJump1` |
| bell_1 | Impact Sounds | `impact_bell_heavy_000` |
| boom_1 | Sci-Fi Sounds | `low_frequency_explosion_000` |
| boom_low_1 | Sci-Fi Sounds | `low_frequency_explosion_000` |
| cards_1 | Casino Audio | `diceThrow1/2` |
| cards_2 | Casino Audio | `diceThrow1/2` |
| chop_1 | RPG Audio | `drawKnife1` |
| click_1 | UI Audio | `click1..4` |
| click_2 | UI Audio | `switch3` |
| click_3 | UI Audio | `switch3` |
| coin_3 | RPG Audio | `handleCoins2` |
| dice_1 | Casino Audio | `diceThrow1/2` |
| dice_2 | Casino Audio | `diceThrow1/2` |
| error_1 | Digital Audio | `phaseJump1` |
| fall_1 | Digital Audio | `phaseJump1` |
| gem_1 | Casino Audio | `chipLay1..3` |
| gem_2 | Casino Audio | `chipsStack1/2` |
| gem_3 | Casino Audio | `cardOpenPackage1` |
| hit_1 | Impact Sounds | `impact_punch_medium/heavy` |
| hit_2 | Impact Sounds | `impact_soft_*` |
| hit_metal_1 | Impact Sounds | `impact_bell_heavy_000` |
| hit_metal_2 | Impact Sounds | `impact_bell_heavy_000` |
| hit_soft_1 | Impact Sounds | `impact_plate_heavy_000` |
| hurt_1 | Impact Sounds | `impact_bell_heavy_000` |
| jump_1 | Digital Audio | `phaseJump1` |
| kill_1 | Impact Sounds | `impact_bell_heavy_000` |
| kill_2 | Impact Sounds | `impact_bell_heavy_000` |
| kill_soft_1 | Impact Sounds | `impact_bell_heavy_000` |
| knife_1 | RPG Audio | `knifeSlice/2` |
| knife_2 | RPG Audio | `chop` |
| pep_1 | Digital Audio | `phaseJump1` |
| pew_1 | Sci-Fi Sounds | `laser_small_000..002` |
| rise_1 | Digital Audio | `lowDown` |
| rise_2 | Digital Audio | `phaseJump1` |
| stinger_steel_1 | Jingle Sounds | `jingles_NES03` |
| stinger_steel_2 | Jingle Sounds | `jingles_NES03` |
| thunder_1 | Sci-Fi Sounds | `low_frequency_explosion_000` |
| thunder_2 | Sci-Fi Sounds | `low_frequency_explosion_000` |
| zap_1 | Digital Audio | `phaserDown2` |
| zap_2 | Digital Audio | `pepSound1/2` |

