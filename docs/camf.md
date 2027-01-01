[azarashi](../README.md) / [Reports](reports.md) / CAMF

English | [日本語](camf.ja.md)

# CAMF

CAMF, the Common Alert Message Format, is the format of warnings that [DCX](dcx.md) and [EWSS](ewss.md) share. This document describes the fields that a warning of DCX (`dcx.AlertBase`) and one of EWSS (`ewss.EmergencyWarning`) both have.

`a1` or `c1` at the beginning of a name is the number of the item in the CAMF specification. The fields from A1 to A10 always have a value, except for `a6a7_hazard_onset_datetime`. The others are `None` when the message does not use them.

## A Fields

| Field | Type | Content |
|---|---|---|
| `a1_message_type` | `str` | `Test`, `Alert`, `Update` or `All Clear` |
| `a2_country_region_name` | `str` | the country or region that issued the warning |
| `a3_provider_identifier` | `str` | the organization that issued the warning |
| `a4_hazard_category` | `str` | the category of the hazard, such as `MET` for meteorological and `GEO` for geophysical ones |
| `a4_hazard_type` | `str` | the type of the hazard |
| `a4_hazard_definition` | `str` | a description of the hazard |
| `a5_severity` | `str` | the severity |
| `a6_hazard_onset_week` | `str` | the week in which the hazard begins: that of the reception or the next one |
| `a7_hazard_onset_time_of_week` | `str` | the day of the week and the time at which the hazard begins |
| `a6a7_hazard_onset_datetime` | `datetime \| None` | the date and time at which the hazard begins, worked out from A6 and A7. `None` for a warning that does not give it. |
| `a8_hazard_duration` | `str` | how long the hazard lasts |
| `a9_type_of_library` | `str` | the kind of library that the instruction is from: the international one or that of a country |
| `a10_library_version` | `str` | the version of the library |
| `a11_international_library_code` | `str \| None` | the identifiers of the instructions of the international library, those of List A and List B joined with `; ` |
| `a11_international_library` | `str \| None` | the instructions of the international library, those of List A and List B joined with a space |
| `a11_international_library_a_code` | `str \| None` | the identifier in List A |
| `a11_international_library_a` | `str \| None` | the instruction in List A |
| `a11_international_library_b_code` | `str \| None` | the identifier in List B |
| `a11_international_library_b` | `str \| None` | the instruction in List B |
| `a11_japanese_library` | `str \| None` | the instruction of the Japanese library in English |
| `a11_japanese_library_ja` | `str \| None` | the instruction of the Japanese library in Japanese |
| `a12_ellipse_centre_latitude` | `float \| None` | the latitude of the centre of the main ellipse, in degrees |
| `a13_ellipse_centre_longitude` | `float \| None` | the longitude of the centre of the main ellipse, in degrees |
| `a14_ellipse_semi_major_axis` | `float \| None` | the semi-major axis of the main ellipse, in km |
| `a15_ellipse_semi_minor_axis` | `float \| None` | the semi-minor axis of the main ellipse, in km |
| `a16_ellipse_azimuth` | `float \| None` | the azimuth of the main ellipse, in degrees from east to north |
| `a17_type_of_specific_settings` | `str \| None` | the kind of details that follow. It decides which of the C or D fields are used. |

`a6a7_hazard_onset_datetime` is worked out from the week of the reception. A6 has only "this week" or "next week", and a warning is repeated with the same A6 and A7. In EWSS, an update and an all clear have the same A6 and A7 too. When one of them is received in a later week, the date can therefore be a week or more after that of the first warning. Until the warning is over, keep the first date while A6 and A7 stay the same. A warning that is first received in a later week has such a late date too, so do not wait for the date to show a warning. In DCX, an all clear can have another A7 than its warning.

A12 to A16 give the main ellipse.

A11 is an instruction that says what to do in the disaster. In the international library, one instruction comes from List A and one from List B. In the Japanese library there is one instruction. When there is no instruction from a list of the international library, the identifier is `IC-A-01` or `IC-B-01` and the instruction is an empty string. When there is none from either, `a11_international_library` is an empty string too.

azarashi supports #1 of the international library and #1 of the Japanese library. For A11 of another library, every field that begins with `a11_` is `None`. `str(report)` then shows the numbers as received, as in `A11 - Instruction: Unsupported library (A9: 0, A10: 1, A11: 97)`. A10 is the version of the other tables of the CAMF too, so the names of such a message, the hazard among them, can be wrong.

## C Fields

| Field | Type | Content |
|---|---|---|
| `c1_refined_latitude_of_centre_of_main_ellipse` | `float \| None` | a finer latitude of the centre of the main ellipse, in degrees |
| `c2_refined_longitude_of_centre_of_main_ellipse` | `float \| None` | a finer longitude of the centre of the main ellipse, in degrees |
| `c3_refined_length_of_semi_major_axis` | `float \| None` | a finer semi-major axis of the main ellipse, in km |
| `c4_refined_length_of_semi_minor_axis` | `float \| None` | a finer semi-minor axis of the main ellipse, in km |
| `c5_latitude_of_centre_of_hazard` | `float \| None` | the latitude of the centre of the hazard, in degrees |
| `c6_longitude_of_centre_of_hazard` | `float \| None` | the longitude of the centre of the hazard, in degrees. It can go beyond ±180: 184.8 is 175.2 degrees west. |
| `c7_shift_of_second_ellipse_centre` | `int \| None` | the distance from the centre of the main ellipse to that of the second one, in lengths of the semi-major axis of the main ellipse |
| `c8_homothetic_factor_of_second_ellipse` | `float \| None` | the size of the second ellipse: how many times as long its axes are as those of the main ellipse |
| `c9_bearing_angle_of_second_ellipse` | `float \| None` | the direction of the second ellipse, in degrees from the azimuth of the main ellipse |
| `c10_instruction_library_for_second_ellipse_code` | `str \| None` | the identifier of the instruction for people in the second ellipse |
| `c10_instruction_library_for_second_ellipse` | `str \| None` | the instruction for people in the second ellipse |

The second ellipse is the main ellipse shifted, scaled and turned. `a16_ellipse_azimuth` plus `c9_bearing_angle_of_second_ellipse` is the azimuth of the second ellipse. It is also the direction in which the centre of the second ellipse lies from that of the main one.

The second ellipse has one of two meanings. When C10 is `IC-C-01`, no instruction, it is a safe place to go to. The text of `IC-A-03` calls it "the area plotted in yellow". With any other instruction it is an area near the hazard, and C10 is the instruction for the people there. People who are in both ellipses follow A11.

The instruction in C10 is `None` too for a version that is not supported. `str(report)` then shows the numbers as received, as in `C10 - Instruction library for second ellipse: Unsupported library (A10: 1, C10: 7)`.

## D Fields

| Field | Type | Content |
|---|---|---|
| `d1_magnitude_on_richter_scale` | `str \| None` | the magnitude of the earthquake |
| `d2_seismic_coefficient` | `str \| None` | the seismic intensity scale |
| `d3_azimuth_from_centre_of_main_ellipse_to_epicentre` | `float \| None` | the azimuth of the epicentre from the centre of the main ellipse, in degrees. The specification does not say which direction is 0. |
| `d4_vector_length_between_centre_of_main_ellipse_and_epicentre` | `float \| None` | the distance from the centre of the main ellipse to the epicentre, in lengths of the semi-major axis of the main ellipse |
| `d5_wave_height` | `str \| None` | the wave height |
| `d6_temperature_range` | `str \| None` | the temperature |
| `d7_hurricane_category` | `str \| None` | the hurricane category |
| `d8_wind_speed` | `str \| None` | the wind speed |
| `d9_rainfall_amounts` | `str \| None` | the amount of rainfall |
| `d10_damage_category` | `str \| None` | the damage category |
| `d11_tornado_probability` | `str \| None` | the probability of a tornado |
| `d12_hail_scale` | `str \| None` | the hail scale |
| `d13_visibility` | `str \| None` | the visibility |
| `d14_snow_depth` | `str \| None` | the snow depth |
| `d15_flood_severity` | `str \| None` | the severity of the flood |
| `d16_lightning_intensity` | `str \| None` | the intensity of lightning |
| `d17_fog_level` | `str \| None` | the fog level |
| `d18_drought_level` | `str \| None` | the drought level |
| `d19_avalanche_warning_level` | `str \| None` | the avalanche warning level |
| `d20_ash_fall_amount_and_impact` | `str \| None` | the amount and the impact of ash fall |
| `d21_geomagnetic_scale` | `str \| None` | the scale of the geomagnetic storm |
| `d22_terrorism_threat_level` | `str \| None` | the terrorism threat level |
| `d23_fire_risk_level` | `str \| None` | the fire risk level |
| `d24_water_quality` | `str \| None` | the water quality |
| `d25_uv_index` | `str \| None` | the UV index |
| `d26_number_of_cases_per_100000_inhabitants` | `str \| None` | the number of cases per 100,000 inhabitants |
| `d27_noise_range` | `str \| None` | the noise |
| `d28_air_quality_index` | `str \| None` | the air quality index |
| `d29_outage_estimated_duration` | `str \| None` | how long the outage is expected to last |
| `d30_nuclear_event_scale` | `str \| None` | the nuclear event scale |
| `d31_chemical_hazard_type` | `str \| None` | the type of chemical hazard |
| `d32_biohazard_level` | `str \| None` | the biohazard level |
| `d33_biohazard_type` | `str \| None` | the type of biohazard |
| `d34_explosive_hazard_type` | `str \| None` | the type of explosive hazard |
| `d35_infection_type` | `str \| None` | the type of infection |
| `d36_typhoon_category` | `str \| None` | the typhoon category |

Which of the D items are used depends on the kind of hazard.

## Undecoded Values

`report.camf` has the value of each item before it is decoded. `report.camf.get_params()` gives them as a dictionary. The [code tables](json.md#code-tables) tell what the codes mean.
