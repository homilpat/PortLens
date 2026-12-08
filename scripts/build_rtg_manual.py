"""Builds the synthetic PL-RTG16 yard crane manual and its graph seed, with the same builder as the PL-STS40 manual.

Self-authored from general crane engineering knowledge. Not manufacturer data; codes, values and procedures are
fictional. Run from the repository root:  python scripts/build_rtg_manual.py
Writes data/synthetic/manuals/SYN-RTG16-v2.md and replaces the PL-RTG16 entries in data/synthetic/seed.json.
"""
import sys

from build_sts_manual import GROUND, HEIGHT, LOTO, PERMIT, WIND, build, cause, enum, num

MODEL, MANUAL, VERSION = "PL-RTG16", "SYN-RTG16", "2"
VARIANT, ASSETS = "rubber-tyred gantry yard crane", ["RTG-01", "RTG-02"]
ENGINE = "Engine stopped and start battery isolated"
PACK = "Battery pack isolated and DC bus discharged"
PARKED = "Crane parked clear of the truck lane with wheels chocked"

# New readings only. Four readings mean exactly the same on this crane as on the quay crane and are reused from the
# seed without being redefined: hoist_encoder_state, landed_signal, twistlock_feedback, spreader_link.
KEYS = [
    num("rtg_fuel_level_pct", "Fuel tank level", "%", "gte", 15, 2, 0, 100, ["fuel_level"]),
    enum("rtg_fuel_filter_state", "Fuel filter and water bowl", ["clean", "clogged", "water_in_bowl"], "clean"),
    num("rtg_start_battery_v", "Engine start battery voltage", "V", "gte", 24, 0.5, 0, 32, ["start_battery"]),
    enum("rtg_radiator_state", "Engine radiator and coolant", ["clear", "fins_blocked", "coolant_low"], "clear"),
    enum("rtg_battery_cooling_state", "Battery pack cooling", ["running", "fan_stopped", "filter_blocked"], "running"),
    enum("rtg_cell_balance_state", "Battery module balance", ["balanced", "one_module_low"], "balanced"),
    enum("rtg_pack_contactor_state", "Battery pack main contactor", ["closes", "stays_open", "chattering"], "closes"),
    enum("rtg_dc_precharge_state", "DC bus pre-charge", ["completes", "times_out"], "completes"),
    enum("rtg_brake_resistor_state", "Braking resistor", ["healthy", "open_circuit", "overheated"], "healthy"),
    enum("rtg_drive_cabinet_cooling", "Drive cabinet cooling", ["running", "fan_stopped", "filter_blocked"], "running"),
    num("rtg_tyre_pressure_kpa", "Lowest tyre pressure", "kPa", "gte", 900, 20, 0, 1300, ["tyre_pressure"]),
    enum("rtg_tyre_condition", "Tyre condition", ["good", "cut", "bulge", "uneven_wear"], "good"),
    enum("rtg_drive_chain_state", "Wheel drive chain", ["good", "slack", "dry_or_worn"], "good"),
    enum("rtg_wheel_turn_signal", "Wheel turning position signal", ["at_position", "between_positions", "missing"],
         "at_position"),
    num("rtg_turn_hyd_pressure_bar", "Wheel turning hydraulic pressure", "bar", "gte", 140, 5, 0, 250),
    enum("rtg_turn_lock_pin", "Wheel turning lock pin", ["engaged", "not_engaged", "stuck"], "engaged"),
    enum("rtg_guide_sensor_state", "Lane guide sensor", ["clear", "dirty", "misaligned"], "clear"),
    enum("rtg_guide_signal", "Lane guide signal", ["steady", "drops_at_one_place", "absent"], "steady"),
    enum("rtg_gantry_encoder_state", "Gantry wheel encoder signal", ["steady", "jumping", "no_signal"], "steady"),
    enum("rtg_sway_sensor_state", "Sway angle sensor", ["steady", "offset", "no_signal"], "steady"),
    enum("rtg_antisway_rope_state", "Anti-sway rope", ["tight", "slack"], "tight"),
    enum("rtg_antisway_damper_state", "Anti-sway damper", ["holding", "no_torque", "overheated"], "holding"),
    enum("rtg_hoist_brake_state", "Hoist brake release", ["full_release", "slow_release", "not_releasing"],
         "full_release"),
    enum("rtg_trolley_cable_chain", "Trolley cable chain", ["good", "snagged", "broken_link"], "good"),
    enum("rtg_stack_laser_state", "Stack height laser distance sensor", ["clear", "dirty_window", "misaligned"],
         "clear"),
    enum("rtg_row_flag_switch", "Trolley row position switch", ["made_at_row", "not_made", "stuck_on"], "made_at_row"),
    enum("rtg_bay_position_state", "Gantry bay position against the yard marks", ["matches", "drifting", "no_signal"],
         "matches"),
    enum("rtg_hoist_height_ref", "Hoist height reference", ["valid", "lost"], "valid"),
    # Readings added with version 2. Most of them are abnormal for several causes and sort the suspects into groups.
    enum("rtg_fault_moment", "When the fault or warning comes",
         ["no_pattern", "hot_days_or_long_work", "at_same_place", "cold_morning"], "no_pattern"),
    enum("rtg_fault_onset", "What happened before the fault first appeared",
         ["nothing_known", "rain_or_washing", "power_cut_or_quick_restart", "change_or_repair",
          "knock_or_hard_landing"], "nothing_known"),
    enum("rtg_fault_course", "How the trouble has developed", ["not_known", "sudden", "grew_slowly"], "not_known"),
    enum("rtg_engine_under_load", "Engine under a heavy lift", ["holds_speed", "loses_power"], "holds_speed"),
    enum("rtg_engine_run_time", "How much the engine runs", ["as_usual", "far_more_than_before"], "as_usual"),
    enum("rtg_hoist_speed_limit", "Hoist speed against the lever", ["follows_lever", "held_slow_by_the_crane"],
         "follows_lever"),
    enum("rtg_gantry_permit", "Gantry travel after a wheel turn", ["allowed", "refused"], "allowed"),
    enum("rtg_gantry_tracking", "How the crane tracks when travelling", ["straight", "off_to_one_side", "wanders"],
         "straight"),
    enum("rtg_gantry_ride", "How the gantry moves", ["smooth", "jerks", "thumps"], "smooth"),
    enum("rtg_swing_decay", "Spreader swing after the trolley stops", ["settles_quickly", "keeps_swinging"],
         "settles_quickly"),
    enum("rtg_landing_bracket_by_eye", "Landing sensor bracket and pin by eye", ["straight_and_free", "bent_or_seized"],
         "straight_and_free"),
]

EVIDENCE = [
    ("rtg_power_screen", "Engine, battery and DC bus screen in the yard crane monitoring system", "monitoring_screen",
     0.1, 0.7, ["rtg_fuel_level_pct", "rtg_start_battery_v", "rtg_cell_balance_state", "rtg_pack_contactor_state",
                "rtg_dc_precharge_state", "rtg_brake_resistor_state", "rtg_engine_run_time"]),
    ("rtg_travel_screen", "Gantry travel and steering screen in the yard crane monitoring system", "monitoring_screen",
     0.1, 0.7, ["rtg_wheel_turn_signal", "rtg_turn_hyd_pressure_bar", "rtg_guide_signal", "rtg_gantry_encoder_state",
                "rtg_sway_sensor_state", "rtg_gantry_permit"]),
    ("rtg_position_screen", "Position and stacking screen in the yard crane monitoring system", "monitoring_screen",
     0.1, 0.7, ["rtg_row_flag_switch", "rtg_bay_position_state", "rtg_hoist_height_ref", "rtg_hoist_speed_limit"]),
    ("rtg_engine_walkround", "Engine room and electrical room inspection with the engine stopped", "external_visual",
     0.4, 0.5, ["rtg_fuel_filter_state", "rtg_radiator_state", "rtg_battery_cooling_state",
                "rtg_drive_cabinet_cooling"]),
    ("rtg_wheel_walkround", "Wheel, tyre and turning gear inspection at ground level", "external_visual", 0.4, 0.5,
     ["rtg_tyre_pressure_kpa", "rtg_tyre_condition", "rtg_drive_chain_state", "rtg_turn_lock_pin",
      "rtg_guide_sensor_state"]),
    ("rtg_trolley_walkround", "Trolley, hoist and anti-sway inspection from the trolley platform", "external_visual",
     0.5, 0.5, ["rtg_hoist_brake_state", "rtg_trolley_cable_chain", "rtg_antisway_rope_state",
                "rtg_antisway_damper_state", "rtg_stack_laser_state", "rtg_landing_bracket_by_eye"]),
    ("rtg_operator_account", "Operator's account and the fault history list", "digital_record", 0.1, 0.7,
     ["rtg_fault_moment", "rtg_fault_onset", "rtg_fault_course", "rtg_engine_under_load", "rtg_gantry_tracking",
      "rtg_gantry_ride", "rtg_swing_decay"]),
]

FAULTS = [
    ("EG01", "Engine generator set fault", [
        cause("fuel_low", "Fuel tank nearly empty", "Fuel system", "common",
              [("rtg_fuel_level_pct", "lt", 15), ("rtg_engine_under_load", "eq", "loses_power", "weak")],
              ["rtg_fuel_filter_state", "rtg_start_battery_v"],
              "The engine loses power under a heavy lift; it surges and then stops; it restarts and runs for a short "
              "time only; the refuelling round was missed or the crane worked a long shift.",
              "Refuel and bleed the fuel system",
              ["Park the crane at the refuelling point and stop the engine", "Fill the tank and check the tank cap seal",
               "Bleed the fuel line with the hand pump until no air comes out",
               "Start the engine and run it without load for five minutes"], [ENGINE, PARKED]),
        cause("fuel_filter_blocked", "Fuel filter clogged or water in the bowl", "Fuel system", "occasional",
              [("rtg_fuel_filter_state", "in", ["clogged", "water_in_bowl"]),
               ("rtg_engine_under_load", "eq", "loses_power", "weak"),
               ("rtg_fault_onset", "eq", "rain_or_washing", "weak")], ["rtg_fuel_level_pct", "rtg_start_battery_v"],
              "The engine loses power under a heavy lift; it idles normally; there is plenty of fuel in the tank; "
              "water or dark sludge can be seen in the filter bowl.",
              "Drain the water bowl and replace the fuel filter",
              ["Drain the water bowl into a container", "Replace the filter element and its seal",
               "Bleed the fuel line with the hand pump", "Run the engine and hoist a heavy container to confirm full power"],
              [PERMIT, ENGINE, PARKED]),
        cause("start_battery_weak", "Engine start battery weak", "Engine start battery", "occasional",
              [("rtg_start_battery_v", "lt", 24), ("rtg_fault_moment", "eq", "cold_morning", "weak")],
              ["rtg_fuel_level_pct"],
              "The starter turns slowly or only clicks; the cab lights dim when the start key is turned; it is worst "
              "on a cold morning; the crane stood unused for some days.",
              "Charge or replace the engine start batteries",
              ["Clean and tighten the battery terminals", "Measure each battery after a rest of ten minutes",
               "Charge the pair, or replace both if one will not hold charge",
               "Start the engine three times in a row and check the charging voltage"], [PERMIT, PARKED]),
        cause("radiator_blocked", "Radiator fins blocked or coolant low", "Engine cooling", "occasional",
              [("rtg_radiator_state", "in", ["fins_blocked", "coolant_low"])], ["rtg_fuel_level_pct"],
              "An engine temperature warning; it comes on hot days or after a long run of work; dust and paper are "
              "packed into the radiator face; a sweet smell or a wet patch under the engine.",
              "Clean the radiator and restore the coolant level",
              ["Let the engine cool before opening the coolant cap", "Blow the radiator fins clean from the fan side",
               "Find and repair any coolant leak, then top up to the mark",
               "Run the engine under load and watch the temperature settle"], [PERMIT, ENGINE, PARKED]),
    ]),
    ("BP02", "Hybrid battery pack fault", [
        cause("pack_cooling_lost", "Battery pack cooling fan stopped or filter blocked", "Battery pack", "common",
              [("rtg_battery_cooling_state", "in", ["fan_stopped", "filter_blocked"]),
               ("rtg_hoist_speed_limit", "eq", "held_slow_by_the_crane", "weak"),
               ("rtg_fault_moment", "eq", "hot_days_or_long_work", "weak")],
              ["rtg_cell_balance_state", "rtg_pack_contactor_state"],
              "A pack temperature warning; it comes on hot days or after a long run of work; the crane limits hoist "
              "speed by itself; no air moves at the battery room outlet or the inlet filter is grey with dust.",
              "Restore battery pack cooling",
              ["Check the cooling fan breaker and that the fan turns freely", "Clean or replace the inlet filter",
               "Replace a seized fan", "Run the crane and confirm the pack temperature falls"], [PERMIT, PACK]),
        cause("module_out_of_balance", "One battery module lower than the others", "Battery pack", "occasional",
              [("rtg_cell_balance_state", "eq", "one_module_low"),
               ("rtg_engine_run_time", "eq", "far_more_than_before", "weak"),
               ("rtg_fault_course", "eq", "grew_slowly", "weak")],
              ["rtg_battery_cooling_state", "rtg_pack_contactor_state"],
              "The pack shows full but empties quickly; the engine runs far more than it used to; the same module is "
              "always the lowest on the screen; it has grown worse slowly over days or weeks.",
              "Balance or replace the low battery module",
              ["Note which module reads low and by how much", "Run the balancing charge and compare again",
               "Replace the module if it is still low after balancing",
               "Work ten lifts and confirm the modules stay together"], [PERMIT, PACK]),
        cause("pack_contactor_open", "Battery pack main contactor not closing", "Battery pack contactor", "rare",
              [("rtg_pack_contactor_state", "in", ["stays_open", "chattering"]),
               ("rtg_engine_run_time", "eq", "far_more_than_before", "weak")], ["rtg_battery_cooling_state"],
              "The engine runs far more than it used to; fuel use is high; no clunk from the battery room at "
              "start-up, or a rattling sound; lowering a container no longer charges the pack.",
              "Repair the battery pack main contactor circuit",
              ["Check the contactor control fuse and the coil supply", "Inspect the contactor tips for burning",
               "Replace the contactor or the failed fuse", "Start up and confirm the pack charges while lowering"],
              [PERMIT, LOTO, PACK]),
    ]),
    ("DB03", "DC bus and drive fault", [
        cause("precharge_timeout", "DC bus pre-charge not completing", "DC bus", "occasional",
              [("rtg_dc_precharge_state", "eq", "times_out"),
               ("rtg_fault_onset", "eq", "power_cut_or_quick_restart", "weak")],
              ["rtg_brake_resistor_state", "rtg_drive_cabinet_cooling"],
              "The drives never become ready after start-up; the fault comes at once, before any motion; often after "
              "the crane was switched off and on again quickly.",
              "Repair the DC bus pre-charge circuit",
              ["Wait the discharge time on the cabinet label and prove the bus dead",
               "Check the pre-charge resistor and its fuse", "Check that the pre-charge contactor pulls in",
               "Replace the failed part and start up three times"], [PERMIT, LOTO, PACK]),
        cause("brake_resistor_failed", "Braking resistor open or overheated", "Braking resistor", "occasional",
              [("rtg_brake_resistor_state", "in", ["open_circuit", "overheated"])], ["rtg_dc_precharge_state"],
              "The trip comes while lowering a heavy container or stopping the gantry; hot air or a burnt smell from "
              "the resistor bank on the roof; hoisting works normally.",
              "Replace the failed braking resistor element",
              ["Let the resistor bank cool", "Measure each element and find the open one",
               "Replace the element and clean the air path through the bank",
               "Lower a heavy container at full speed and confirm no trip"], [PERMIT, LOTO, PACK, HEIGHT]),
        cause("drive_cabinet_hot", "Drive cabinet fan stopped or filter blocked", "Drive cabinet", "common",
              [("rtg_drive_cabinet_cooling", "in", ["fan_stopped", "filter_blocked"]),
               ("rtg_fault_moment", "eq", "hot_days_or_long_work", "weak")], ["rtg_dc_precharge_state"],
              "Drive trips that clear after a rest; it comes on hot days or after a long run of work; the electrical "
              "room is hot to walk into; the cabinet filter mat is dark with dust.",
              "Restore drive cabinet cooling",
              ["Replace the cabinet filter mats", "Check each cabinet fan runs and replace a stopped one",
               "Check the electrical room air conditioner is cooling",
               "Work for an hour and confirm the drive temperature stays normal"], [PERMIT, LOTO]),
    ]),
    ("GW04", "Gantry wheel drive fault", [
        cause("tyre_pressure_low", "Tyre pressure low", "Tyres", "common",
              [("rtg_tyre_pressure_kpa", "lt", 900), ("rtg_gantry_tracking", "eq", "off_to_one_side", "weak")],
              ["rtg_tyre_condition", "rtg_drive_chain_state"],
              "One corner sits lower and the tyre bulges at the ground; the crane pulls to that side when travelling; "
              "the gantry motor on that side draws more current.",
              "Inflate the tyre and find the leak",
              ["Stand to the side of the tyre, never in front of the rim", "Inflate inside the safety cage or with a "
               "clip-on chuck and a long hose", "Check the valve and the rim seat with soapy water",
               "Measure the pressure again after one hour"], [PERMIT, PARKED, GROUND]),
        cause("tyre_damaged", "Tyre cut, bulged or unevenly worn", "Tyres", "occasional",
              [("rtg_tyre_condition", "in", ["cut", "bulge", "uneven_wear"])], ["rtg_drive_chain_state"],
              "A thump once per wheel turn; cord showing in a cut or a lump on the side wall; one tyre worn smooth on "
              "one edge.",
              "Replace the damaged tyre",
              ["Take the crane out of service and keep people away from the tyre", "Deflate the tyre fully before "
               "loosening any wheel nut", "Jack and support the corner on rated stands", "Fit the replacement wheel and "
               "tighten the nuts in the cross pattern", "Inflate to the pressure on the plate and check the nuts again "
               "after the first shift"], [PERMIT, LOTO, PARKED, GROUND]),
        cause("drive_chain_slack", "Wheel drive chain slack or worn", "Wheel drive", "occasional",
              [("rtg_drive_chain_state", "in", ["slack", "dry_or_worn"]), ("rtg_gantry_ride", "eq", "jerks", "weak")],
              ["rtg_tyre_condition"],
              "A clatter from one wheel corner when the gantry starts or reverses; the chain hangs in a belly or "
              "looks dry and red; the gantry moves in jerks.",
              "Tension and lubricate the wheel drive chain",
              ["Remove the chain guard", "Measure the chain sag and the wear against the marks",
               "Replace a chain past the wear mark, otherwise set the tension", "Lubricate and refit the guard",
               "Travel both ways and listen at that corner"], [PERMIT, LOTO, PARKED]),
    ]),
    ("WT05", "Wheel turning fault", [
        cause("turn_sensor_not_seen", "Wheel turning position sensor not seen", "Wheel turning gear", "common",
              [("rtg_wheel_turn_signal", "in", ["between_positions", "missing"]),
               ("rtg_gantry_permit", "eq", "refused", "weak")], ["rtg_turn_hyd_pressure_bar", "rtg_turn_lock_pin"],
              "All wheels have turned fully by eye, but the screen does not show the new direction; gantry travel "
              "stays blocked after the turn; mud or a bent bracket at one corner.",
              "Reset the wheel turning position sensor",
              ["Find the corner whose position is not seen", "Clean the sensor and its target",
               "Set the gap and lock the bracket", "Turn the wheels to both positions three times and confirm the signals"],
              [PERMIT, LOTO, PARKED]),
        cause("turn_pressure_low", "Wheel turning hydraulic pressure low", "Wheel turning hydraulic unit", "occasional",
              [("rtg_turn_hyd_pressure_bar", "lt", 140), ("rtg_gantry_permit", "eq", "refused", "weak"),
               ("rtg_fault_course", "eq", "grew_slowly", "weak")], ["rtg_turn_lock_pin"],
              "The wheels turn slowly or stop part way; the turning pump whines; oil on the ground under a turning "
              "cylinder or a low level in the tank sight glass; it has grown worse slowly over days or weeks.",
              "Restore wheel turning hydraulic pressure",
              ["Check the oil level and look for leaking hoses and cylinders", "Repair the leak and refill to the mark",
               "Check the pump and the relief valve setting against the plate",
               "Turn the wheels to both positions and confirm the pressure holds"], [PERMIT, LOTO, PARKED]),
        cause("turn_lock_pin_out", "Wheel turning lock pin not engaged", "Wheel turning lock pin", "occasional",
              [("rtg_turn_lock_pin", "in", ["not_engaged", "stuck"]), ("rtg_gantry_permit", "eq", "refused", "weak")],
              ["rtg_turn_hyd_pressure_bar"],
              "The wheels reach the new position but one pin stays out; the pin is rusty or packed with dirt; gantry "
              "travel stays blocked after the turn.",
              "Free and grease the wheel turning lock pin",
              ["Find the corner whose pin is out", "Clean the pin and its hole and remove burrs",
               "Grease the pin and check its cylinder or spring", "Turn the wheels both ways and confirm every pin drops in"],
              [PERMIT, LOTO, PARKED]),
    ]),
    ("AS06", "Gantry auto-steering fault", [
        cause("guide_sensor_dirty", "Lane guide sensor dirty or knocked out of line", "Lane guide sensor", "common",
              [("rtg_guide_sensor_state", "in", ["dirty", "misaligned"])],
              ["rtg_guide_signal", "rtg_gantry_encoder_state"],
              "The crane wanders in every lane and the operator must correct by hand; mud or rubber dust covers the "
              "sensor under the sill beam; the bracket shows a fresh knock; it started after rain or washing.",
              "Clean and align the lane guide sensor",
              ["Clean the sensor face", "Check the bracket and the height above the ground against the plate",
               "Align the sensor to the centre mark", "Travel one full lane on auto-steering and watch the offset"],
              [PERMIT, PARKED]),
        cause("guide_line_broken", "Lane guide line damaged in the pavement", "Yard lane guide line", "occasional",
              [("rtg_guide_signal", "in", ["drops_at_one_place", "absent"]),
               ("rtg_fault_moment", "eq", "at_same_place", "weak")], ["rtg_guide_sensor_state"],
              "Auto-steering drops out in one lane; it happens at the same place every time; other lanes are fine; "
              "new pavement repair or a deep rut at that place.",
              "Report and bridge the damaged lane guide line",
              ["Mark the place where the signal drops", "Steer by hand through that place at low speed",
               "Report the location to the yard civil team for repair",
               "After the repair, travel the lane on auto-steering"], []),
        cause("gantry_encoder_fault", "Gantry wheel encoder signal unstable", "Gantry encoder", "occasional",
              [("rtg_gantry_encoder_state", "in", ["jumping", "no_signal"]),
               ("rtg_gantry_tracking", "eq", "off_to_one_side", "weak"), ("rtg_gantry_ride", "eq", "jerks", "weak")],
              ["rtg_guide_sensor_state", "rtg_guide_signal"],
              "The crane crabs, with one side ahead of the other; the two side speeds on the screen do not agree at "
              "steady travel; the gantry moves in jerks.",
              "Repair the gantry wheel encoder",
              ["Find the side whose speed reading jumps", "Check the encoder coupling, cable and plug",
               "Replace the faulty part", "Travel one lane and confirm both sides read the same speed"],
              [PERMIT, LOTO, PARKED]),
    ]),
    ("SW07", "Anti-sway fault", [
        cause("sway_sensor_offset", "Sway angle sensor out of calibration or not reading", "Sway angle sensor", "common",
              [("rtg_sway_sensor_state", "in", ["offset", "no_signal"]),
               ("rtg_fault_onset", "eq", "change_or_repair", "weak")],
              ["rtg_antisway_rope_state", "rtg_antisway_damper_state"],
              "The spreader hangs still but the screen shows an angle; the trolley makes small corrections with no "
              "sway to correct; it started straight after a change or repair.",
              "Calibrate the sway angle sensor",
              ["Hang the empty spreader free in calm wind", "Check the sensor mounting and its plug",
               "Zero the sensor with the spreader still", "Make three trolley moves and confirm the spreader settles"],
              [PERMIT, WIND, HEIGHT]),
        cause("antisway_rope_slack", "Anti-sway rope slack", "Anti-sway rope", "occasional",
              [("rtg_antisway_rope_state", "eq", "slack"), ("rtg_swing_decay", "eq", "keeps_swinging", "weak"),
               ("rtg_fault_course", "eq", "grew_slowly", "weak")], ["rtg_antisway_damper_state"],
              "The spreader keeps swinging for a long time after the trolley stops; one of the diagonal ropes hangs "
              "loose; landing on a container takes several tries; it has grown worse slowly over days or weeks.",
              "Tension the anti-sway rope",
              ["Land the spreader", "Inspect the slack rope along its length and at both ends",
               "Tension to the mark on the tensioner", "Make three trolley moves and time how fast the swing dies"],
              [PERMIT, LOTO, GROUND, HEIGHT]),
        cause("antisway_damper_failed", "Anti-sway damper gives no torque", "Anti-sway damper", "rare",
              [("rtg_antisway_damper_state", "in", ["no_torque", "overheated"]),
               ("rtg_swing_decay", "eq", "keeps_swinging", "weak")], ["rtg_antisway_rope_state"],
              "The spreader keeps swinging for a long time after the trolley stops; the anti-sway ropes are tight; "
              "one damper drum turns freely by hand; a hot or burnt smell at the damper.",
              "Replace the anti-sway damper",
              ["Land the spreader and take the tension off the anti-sway rope", "Check the damper supply and its plug",
               "Replace the damper unit if the supply is good", "Tension the rope and make three trolley moves"],
              [PERMIT, LOTO, GROUND, HEIGHT]),
    ]),
    ("HT08", "Hoist and trolley fault", [
        cause("hoist_speed_feedback", "Hoist speed feedback unstable or lost", "Hoist encoder", "occasional",
              [("hoist_encoder_state", "in", ["jumping", "no_signal"]),
               ("rtg_fault_onset", "eq", "rain_or_washing", "weak")], ["rtg_hoist_brake_state"],
              "The hoist hunts at steady speed or trips as soon as it is commanded; a ticking sound at the back of "
              "the hoist motor; it started after rain or washing.",
              "Repair the hoist speed feedback",
              ["Remove the encoder cover", "Check the coupling, the plug and the cable for water and looseness",
               "Replace the worn or wet part", "Run the hoist slowly up and down and confirm a steady speed reading"],
              [PERMIT, LOTO, GROUND]),
        cause("hoist_brake_slow", "Hoist brake slow to release", "Hoist brake", "occasional",
              [("rtg_hoist_brake_state", "in", ["slow_release", "not_releasing"]),
               ("rtg_fault_moment", "eq", "cold_morning", "weak")], ["hoist_encoder_state"],
              "The hoist motor hums and strains before the load moves; a hot smell from the brake after a few lifts; "
              "it is worst on a cold morning.",
              "Service the hoist brake release",
              ["Confirm the spreader is landed and the ropes are slack", "Check the brake supply and the release unit",
               "Set the air gap to the value on the brake plate", "Release and close the brake ten times without load",
               "Lift a light container and confirm a clean start"], [PERMIT, LOTO, GROUND]),
        cause("cable_chain_snagged", "Trolley cable chain snagged or broken", "Trolley cable chain", "occasional",
              [("rtg_trolley_cable_chain", "in", ["snagged", "broken_link"]),
               ("rtg_fault_moment", "eq", "at_same_place", "weak")], [],
              "The trolley trips on the girder; it happens at the same place every time; the cable chain lies twisted "
              "in its trough; a cracking noise when the trolley passes that place.",
              "Free and repair the trolley cable chain",
              ["Stop trolley travel", "Clear the trough and lay the chain straight",
               "Replace broken links and any cable with a damaged sheath",
               "Travel the full girder length slowly and watch the chain"], [PERMIT, LOTO, HEIGHT]),
    ]),
    ("SL09", "Spreader lock fault", [
        cause("landing_sensor_bent", "Landing sensor bracket bent or its pin seized", "Spreader landing sensor", "common",
              [("rtg_landing_bracket_by_eye", "eq", "bent_or_seized"),
               ("landed_signal", "in", ["partial", "none"], "weak"),
               ("rtg_fault_onset", "eq", "knock_or_hard_landing", "weak")], ["spreader_link"],
              "The spreader sits flat on the container but the locks stay blocked; one landed light is off; it "
              "follows a knock or a hard landing.",
              "Straighten the landing sensor bracket and free the pin",
              ["Find the corner without a landed signal", "Free the pin and check that it springs back",
               "Straighten or replace the bracket and set the sensor gap",
               "Land on a container three times and confirm all four signals"], [PERMIT, LOTO, GROUND]),
        cause("lock_signal_disagrees", "One twistlock signal disagrees with the others", "Spreader twistlock", "common",
              [("twistlock_feedback", "eq", "one_differs"),
               ("rtg_fault_onset", "eq", "knock_or_hard_landing", "weak")], ["spreader_link", "landed_signal"],
              "All four locks turn by eye; one lock light is the odd one out; it follows a knock or a hard landing.",
              "Reset the odd twistlock signal sensor",
              ["Find the corner whose signal is the odd one", "Check the sensor, its target and its plug",
               "Set the gap and lock the bracket", "Lock and unlock five times on a container and confirm the signals"],
              [PERMIT, LOTO, GROUND]),
        cause("headblock_plug_loose", "Spreader cable plug loose at the headblock", "Spreader cable", "occasional",
              [("spreader_link", "in", ["intermittent", "lost"]),
               ("landed_signal", "in", ["partial", "none"], "weak"),
               ("rtg_fault_onset", "eq", "change_or_repair", "weak")], [],
              "Several spreader lights flicker together; the fault comes when the spreader swings; it started "
              "straight after a change or repair; the plug latch is not fully home.",
              "Re-seat the spreader cable plug",
              ["Land the spreader and switch off spreader power", "Open the plug and check for water and bent pins",
               "Dry or replace the plug, then close the latch fully",
               "Confirm every spreader signal with the spreader hanging and landed"], [PERMIT, LOTO, GROUND]),
    ]),
    ("CP10", "Container position detection fault", [
        cause("stack_laser_dirty", "Stack height laser distance sensor dirty or out of line", "Stack height sensor",
              "common",
              [("rtg_stack_laser_state", "in", ["dirty_window", "misaligned"]),
               ("rtg_hoist_speed_limit", "eq", "held_slow_by_the_crane", "weak")],
              ["rtg_hoist_height_ref", "rtg_row_flag_switch"],
              "The crane slows far above the stack or refuses to lower over an empty slot; the stack height on the "
              "screen is wrong in every row; worse after rain or on dusty days.",
              "Clean and align the stack height laser distance sensor",
              ["Clean the sensor window with a soft cloth", "Check the bracket for knocks and loose bolts",
               "Align the sensor to the reference mark on the ground",
               "Compare the measured height with a stack of known height"], [PERMIT, LOTO, HEIGHT]),
        cause("row_switch_not_made", "Trolley row position switch not made or stuck", "Trolley row switch", "occasional",
              [("rtg_row_flag_switch", "in", ["not_made", "stuck_on"])],
              ["rtg_stack_laser_state", "rtg_hoist_height_ref"],
              "The trolley stops over the row, but the row number on the screen is wrong or blank; the trouble is at "
              "one row only; the switch flag on the girder is bent or loose.",
              "Reset the trolley row position switch",
              ["Park the trolley at the row that is not seen", "Check the switch, its flag and its cable",
               "Set the gap, or replace a switch that does not change state",
               "Travel across all rows and confirm each row number"], [PERMIT, LOTO, HEIGHT]),
        cause("bay_position_drift", "Gantry bay position drifting from the yard marks", "Gantry position encoder",
              "occasional",
              [("rtg_bay_position_state", "in", ["drifting", "no_signal"]),
               ("rtg_fault_course", "eq", "grew_slowly", "weak")], ["rtg_row_flag_switch", "rtg_stack_laser_state"],
              "The crane stops a little short of the bay mark or a little past it; the error grows with the distance "
              "travelled and is worse on wet pavement; the truck driver has to move to meet the spreader; it has "
              "grown worse slowly over days or weeks.",
              "Re-reference the gantry bay position",
              ["Check the measuring wheel or encoder for slip and wear", "Check the encoder cable and plug",
               "Replace the worn part", "Drive to the reference mark and set the bay position",
               "Travel five bays and compare with the yard marks"], [PERMIT, PARKED]),
        cause("height_reference_lost", "Hoist height reference lost", "Hoist position encoder", "rare",
              [("rtg_hoist_height_ref", "eq", "lost"),
               ("rtg_hoist_speed_limit", "eq", "held_slow_by_the_crane", "weak"),
               ("rtg_fault_onset", "eq", "power_cut_or_quick_restart", "weak")],
              ["rtg_stack_laser_state", "rtg_row_flag_switch"],
              "The crane limits hoist speed by itself; it began after a power cut or an encoder change; the height on "
              "the screen shows dashes; stacking is blocked in every row.",
              "Re-reference the hoist height",
              ["Raise the empty spreader slowly to the upper reference limit switch",
               "Confirm the height value is taken over at the switch",
               "Lower to the ground and compare the reading with the zero mark",
               "Stack one container on a stack of known height"], [PERMIT, WIND]),
    ]),
]

INTRO = f"""# {MODEL} Rubber-Tyred Gantry Yard Crane — Maintenance and Troubleshooting Manual

Document {MANUAL}, version {VERSION}. **Synthetic.** Written for PortLens from general crane engineering knowledge.
It describes a fictional crane. Fault codes, limits and procedures are invented and must not be used on real
equipment. It is not derived from any manufacturer's manual.

<!-- page 2 -->
## Page 2 — Safety rules that come before every procedure

1. No one works on the crane without a work permit for that job.
2. Isolate, lock out and tag before touching drives, brakes, ropes, wheels or the spreader. Each person fits their
   own lock.
3. Park clear of the truck lane and chock the wheels before any work at ground level. Trucks keep moving in the yard.
4. The DC bus and the battery pack stay live after the engine stops. Wait the discharge time on the cabinet label
   and prove the bus dead before touching it.
5. A tyre at working pressure stores a great deal of energy. Stand to the side, inflate from a distance, and deflate
   fully before loosening a wheel nut.
6. Never work under a hanging load or a hanging spreader. Land it or put it on stands.
7. Never bypass a limit switch, an interlock or an emergency stop to get the crane moving.
8. No open flame or hot work near the fuel tank or the battery room.

<!-- page 3 -->
## Page 3 — How to use this manual

Each fault code has its own section. A section lists the possible causes. For every cause it gives the typical
signs, the evidence that points to it, the safety checks and the steps. A reading marked "also seen with other
causes" supports the cause but does not settle it; the unmarked reading, or the combination of the marked ones,
tells the cause apart. Ask the operator first when the fault comes, what happened before it and how it has
developed: these answers are shared by several causes and sort the suspects into groups. Confirm the cause with
its evidence before starting the steps. If nothing fits, record what you saw and what you did; the records
manager decides whether it is added to the manual.

<!-- page 4 -->
## Page 4 — Readings and where to take them

The landed, twistlock, spreader cable and hoist encoder readings are on the load and drive screens that this crane
shares with the terminal's other cranes. The other readings are taken as follows.

"""

APPENDIX = """## Appendix A — Routine checks

| Interval | Check |
|---|---|
| Every shift | Fuel level; tyres by eye; wheel turning to both positions; twistlock and landed lights; brake action on the first lift |
| Weekly | Tyre pressures; fuel filter water bowl; radiator face; battery room and drive cabinet filters; wheel drive chains |
| Monthly | Hoist and anti-sway ropes along their full length; wheel turning lock pins and hydraulic hoses; lane guide sensor height |
| Six-monthly | Battery module balance record; braking resistor elements; position reference checks against the yard marks; limit switch function tests |

Tyre and rope discard decisions follow the standards used by the terminal, not this table.
"""

if __name__ == "__main__":
    print("fault codes: %d, causes: %d, pages: %d" % build(sys.modules[__name__]))
