"""Builds the synthetic PL-STS40 maintenance manual and its graph seed from one source, so page references match.

Self-authored from general crane engineering knowledge. Not manufacturer data; codes, values and procedures are
fictional. Run from the repository root:  python scripts/build_sts_manual.py
Writes data/synthetic/manuals/SYN-STS40-v3.md and replaces the PL-STS40 entries in data/synthetic/seed.json.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

MODEL, MANUAL, VERSION = "PL-STS40", "SYN-STS40", "3"
VARIANT, ASSETS = "ship-to-shore container crane", ["QC-01", "QC-02"]
PERMIT = "Work permit issued"
LOTO = "Crane isolated, locked out and tagged"
GROUND = "Spreader landed and ropes slack"
BOOM = "Boom down and latched, trolley parked"
WIND = "Wind below the working limit"
HEIGHT = "Fall protection worn and anchored"


def enum(key, label, values, normal, aliases=()):
    return {"key": key, "type": "enum", "unit": None, "normal_op": "eq", "normal_value": normal, "margin": None,
            "label": label, "aliases": list(aliases), "values": values}


def num(key, label, unit, op, value, margin, lo, hi, aliases=()):
    return {"key": key, "type": "number", "unit": unit, "normal_op": op, "normal_value": value, "margin": margin,
            "label": label, "aliases": list(aliases), "range": [lo, hi]}


# Readings a technician can take without opening live equipment. Keys already in the seed are reused, not redefined.
KEYS = [
    enum("brake_thruster_state", "Hoist brake thruster", ["full_stroke", "partial_stroke", "no_stroke", "leaking"], "full_stroke"),
    enum("brake_supply", "Hoist brake supply", ["present", "absent"], "present"),
    num("brake_lining_mm", "Hoist brake lining thickness", "mm", "gte", 5, 0.5, 0, 20, ["lining"]),
    num("hoist_load_t", "Load under the spreader", "t", "lte", 65, 2, 0, 120, ["load_tonnes"]),
    enum("load_cell_state", "Load cell signal", ["steady", "drifting", "no_signal"], "steady"),
    enum("hoist_encoder_state", "Hoist encoder signal", ["steady", "jumping", "no_signal"], "steady"),
    num("hoist_motor_temp_c", "Hoist motor winding temperature", "C", "lte", 120, 3, -20, 220),
    enum("motor_blower_state", "Hoist motor blower", ["running", "stopped", "weak_airflow"], "running"),
    enum("thermistor_state", "Motor thermistor circuit", ["plausible", "open_circuit", "short_circuit"], "plausible"),
    enum("slack_rope_switch", "Slack rope switch", ["normal", "tripped"], "normal"),
    enum("rope_condition", "Hoist rope condition", ["good", "broken_wires", "kinked", "corroded"], "good"),
    enum("rope_seating", "Rope seating on sheaves and drum", ["seated", "off_groove", "crossed_on_drum"], "seated"),
    enum("spreader_level", "Spreader level when hanging free", ["level", "tilted"], "level"),
    enum("landed_signal", "Landed signals on the spreader", ["all_four", "partial", "none"], "all_four"),
    enum("twistlock_feedback", "Twistlock feedback", ["all_agree", "one_differs", "none"], "all_agree"),
    enum("twistlock_movement", "Twistlock movement by eye", ["turns_freely", "stiff", "jammed"], "turns_freely"),
    num("spreader_hyd_pressure_bar", "Spreader hydraulic pressure", "bar", "gte", 110, 5, 0, 250),
    enum("spreader_oil_level", "Spreader hydraulic oil level", ["normal", "low"], "normal"),
    enum("spreader_link", "Spreader cable and connector", ["healthy", "intermittent", "lost"], "healthy"),
    enum("telescope_signal", "Telescope position signal", ["at_position", "between_positions", "missing"], "at_position"),
    enum("telescope_motion", "Telescope movement by eye", ["smooth", "jerky", "stuck"], "smooth"),
    enum("valve_coil_state", "Spreader valve coil", ["energises", "no_response"], "energises"),
    enum("trolley_rope_tension", "Trolley rope tension", ["normal", "slack"], "normal"),
    enum("trolley_encoder_state", "Trolley position signal", ["steady", "jumping", "no_signal"], "steady"),
    enum("festoon_condition", "Festoon cable and carriers", ["good", "snagged", "damaged"], "good"),
    enum("trolley_wheel_condition", "Trolley wheels and rail", ["good", "flange_wear", "rail_joint_step"], "good"),
    enum("gantry_skew_state", "Gantry skew", ["aligned", "skewed"], "aligned"),
    enum("rail_clamp_state", "Rail clamps", ["released", "clamped", "mismatch"], "released"),
    enum("gantry_brake_state", "Gantry wheel brakes", ["released", "dragging"], "released"),
    enum("anticollision_sensor", "Anti-collision sensor", ["clear", "dirty", "misaligned"], "clear"),
    enum("cable_reel_tension", "Cable reel tension", ["normal", "slack", "over_tension"], "normal"),
    enum("slipring_condition", "Cable reel slip rings", ["clean", "worn", "arcing_marks"], "clean"),
    enum("cable_guide_state", "Cable guide", ["free", "jammed"], "free"),
    num("wind_speed_ms", "Wind speed", "m/s", "lte", 20, 1, 0, 60, ["wind"]),
    enum("anemometer_state", "Anemometer", ["turning", "frozen", "no_signal"], "turning"),
    enum("boom_latch_signal", "Boom latch signal", ["latched", "unlatched", "mismatch"], "latched"),
    enum("boom_latch_by_eye", "Boom latch by eye", ["engaged", "not_engaged"], "engaged"),
    enum("boom_rope_state", "Boom hoist rope", ["tight", "slack"], "tight"),
    enum("network_state", "Control network", ["healthy", "intermittent", "lost"], "healthy"),
    enum("remote_io_power", "Remote I/O station power", ["on", "off"], "on"),
    enum("estop_chain", "Emergency stop chain", ["closed", "open"], "closed"),
    # Readings added with version 2 of the manual. The sts_ prefix keeps them apart from other cranes' readings.
    enum("sts_hoist_drive_cooling", "Hoist drive cabinet cooling", ["running", "fan_stopped", "filter_blocked"], "running"),
    enum("sts_brake_resistor_state", "Hoist braking resistor", ["healthy", "open_circuit", "overheated"], "healthy"),
    enum("sts_dc_precharge_state", "Hoist drive DC bus pre-charge", ["completes", "times_out"], "completes"),
    enum("sts_trolley_brake_state", "Trolley brake", ["releases_and_holds", "not_releasing", "lining_worn"],
         "releases_and_holds"),
    enum("sts_trolley_coupling_state", "Trolley drive coupling", ["tight", "backlash", "element_broken"], "tight"),
    enum("sts_boom_brake_state", "Boom hoist brake", ["holding", "slipping", "not_releasing"], "holding"),
    enum("sts_boom_encoder_state", "Boom angle signal", ["steady", "jumping", "no_signal"], "steady"),
    enum("sts_storm_pin_state", "Storm pins", ["raised", "lowered", "mismatch"], "raised"),
    enum("sts_gantry_motor_state", "Gantry motors", ["all_driving", "one_not_driving"], "all_driving"),
    enum("sts_gantry_wheel_state", "Gantry wheels", ["good", "flange_wear", "flat_spot"], "good"),
    enum("sts_hv_supply_state", "High-voltage supply", ["present", "phase_missing", "absent"], "present"),
    num("sts_transformer_temp_c", "Main transformer temperature", "C", "lte", 100, 3, -20, 200),
    enum("sts_transformer_fan_state", "Transformer room fan", ["running", "stopped"], "running"),
    enum("sts_ups_state", "Control system UPS", ["on_mains", "on_battery", "battery_fault"], "on_mains"),
    num("sts_control_24v", "24 V control supply voltage", "V", "gte", 23, 0.5, 0, 30),
    enum("sts_plc_state", "Crane PLC", ["run", "stop", "module_fault"], "run"),
    enum("sts_io_module_state", "Remote I/O modules", ["healthy", "channel_fault", "module_missing"], "healthy"),
    enum("sts_joystick_state", "Joystick signal at rest", ["zero", "offset", "no_signal"], "zero"),
    enum("sts_seat_switch", "Operator seat switch", ["made", "not_made"], "made"),
    enum("sts_cabin_level_state", "Cabin levelling", ["level", "tilted", "not_responding"], "level"),
    enum("sts_aviation_light_state", "Aviation warning lights", ["all_lit", "one_out", "all_out"], "all_lit"),
    enum("sts_floodlight_state", "Boom and trolley floodlights", ["all_lit", "some_out", "flickering"], "all_lit"),
    enum("sts_lube_pump_state", "Central grease pump", ["cycling", "not_cycling"], "cycling"),
    enum("sts_lube_reservoir", "Grease reservoir", ["filled", "empty"], "filled"),
    enum("sts_lube_line_state", "Grease lines and distributors", ["flowing", "blocked", "broken_line"], "flowing"),
    enum("sts_gearbox_oil_level", "Hoist gearbox oil level", ["normal", "low"], "normal"),
    num("sts_gearbox_oil_temp_c", "Hoist gearbox oil temperature", "C", "lte", 85, 3, -20, 150),
    enum("sts_gearbox_vibration", "Hoist gearbox vibration and noise", ["normal", "raised", "knocking"], "normal"),
    enum("sts_gearbox_oil_condition", "Hoist gearbox oil in the sight glass", ["clear", "milky", "dark_burnt"], "clear"),
    enum("sts_motor_coupling_state", "Hoist motor coupling", ["tight", "backlash", "element_broken"], "tight"),
    enum("sts_drum_coupling_wear", "Hoist drum coupling wear pointer", ["within_mark", "at_limit"], "within_mark"),
    enum("sts_coupling_alignment", "Hoist motor to gearbox alignment", ["aligned", "misaligned"], "aligned"),
    enum("sts_mh_fan_state", "Machinery house ventilation fan", ["running", "stopped"], "running"),
    enum("sts_mh_filter_state", "Machinery house inlet filters", ["clean", "blocked"], "clean"),
    enum("sts_eroom_aircon_state", "Electrical room air conditioner", ["cooling", "not_cooling", "water_leak"], "cooling"),
    enum("sts_fire_panel_state", "Fire detection panel", ["normal", "alarm", "detector_fault", "supply_fault"], "normal"),
    enum("sts_elevator_door_state", "Elevator landing doors", ["closed_and_locked", "not_locked"], "closed_and_locked"),
    enum("sts_elevator_safety_state", "Elevator safety gear", ["ready", "tripped"], "ready"),
    enum("sts_elevator_cable_state", "Elevator trailing cable", ["free", "snagged"], "free"),
    enum("sts_tls_cylinder_state", "Trim, list and skew cylinders", ["follow_command", "drifting", "not_moving"],
         "follow_command"),
    enum("sts_tls_position_signal", "Trim, list and skew position signal", ["plausible", "out_of_range"], "plausible"),
    enum("sts_snag_state", "Snag protection", ["ready", "tripped"], "ready"),
    num("sts_snag_pressure_bar", "Snag protection accumulator pressure", "bar", "gte", 180, 5, 0, 300),
    enum("sts_snag_cylinder_state", "Snag cylinders", ["home", "extended", "mismatch"], "home"),
    enum("sts_hoist_limit_state", "Hoist end limit switches", ["follow_position", "upper_stuck", "lower_stuck"],
         "follow_position"),
    enum("sts_hoist_position_sync", "Hoist position against the geared limit switch", ["matches", "offset"], "matches"),
    enum("sts_trolley_limit_state", "Trolley end limit switches", ["follow_position", "stuck_made", "not_made_at_end"],
         "follow_position"),
    enum("sts_boom_limit_state", "Boom up and down limit switches", ["follow_position", "up_not_made", "down_not_made"],
         "follow_position"),
    # Readings added with version 3. Most of them are abnormal for several causes: they sort the suspects into
    # groups, and a second reading then tells the causes of one group apart.
    enum("sts_fault_moment", "When the fault or warning comes",
         ["no_pattern", "at_once_on_command", "when_lowering", "after_heavy_lifts", "hot_afternoons", "at_same_place",
          "with_trolley_travel", "with_gantry_travel", "first_thing_in_shift"], "no_pattern"),
    enum("sts_fault_onset", "What happened before the fault first appeared",
         ["nothing_known", "rain_or_washing", "supply_dip_or_outage", "part_changed", "other_work_nearby",
          "knock_or_hard_landing", "strong_wind"], "nothing_known"),
    enum("sts_fault_course", "How the trouble has developed", ["not_known", "sudden", "grew_slowly"], "not_known"),
    enum("sts_signal_dropout", "Signals dropping out together",
         ["none", "group_from_one_place", "several_unrelated"], "none"),
    enum("sts_hoist_motor_current", "Hoist motor current for the load carried", ["normal", "high"], "normal"),
    enum("sts_hoist_duty_state", "Hoist lifts in the last hour against the duty rating",
         ["within_rating", "above_rating"], "within_rating"),
    enum("sts_dc_bus_state", "Hoist drive DC bus voltage", ["normal", "low", "high"], "normal"),
    enum("sts_hoist_brake_temp", "Hoist brake disc temperature", ["normal", "hot"], "normal"),
    enum("sts_spreader_pump_state", "Spreader hydraulic pump", ["cycles_normally", "runs_all_the_time"],
         "cycles_normally"),
    enum("sts_landing_pin_by_eye", "Landing pins by eye", ["free", "dirty_or_bent"], "free"),
    enum("sts_spreader_landing_contact", "How the spreader meets the container", ["flat", "one_end_first"], "flat"),
    enum("sts_trolley_stop_accuracy", "Where the trolley stops against the commanded position",
         ["on_target", "overshoots", "wrong_place"], "on_target"),
    enum("sts_gantry_permit", "Gantry travel permission", ["allowed", "refused"], "allowed"),
    enum("sts_trolley_on_boom_permit", "Trolley travel onto the boom", ["allowed", "refused"], "allowed"),
    enum("sts_gantry_motor_current", "Gantry drive current, side against side", ["even", "one_side_high"], "even"),
    enum("sts_mh_temp_state", "Machinery house air temperature", ["normal", "high"], "normal"),
    enum("sts_eroom_temp_state", "Electrical and transformer room air temperature", ["normal", "high"], "normal"),
    enum("sts_bearing_grease_state", "Fresh grease at the bearing seals",
         ["fresh_collar", "dry_everywhere", "dry_at_one_point"], "fresh_collar"),
    enum("sts_gearbox_plug_record", "Hoist gearbox magnetic plug at the last oil check", ["clean", "metal_flakes"],
         "clean"),
]

EVIDENCE = [
    ("sts_drive_screen", "Drive status screen in the crane monitoring system", "monitoring_screen", 0.1, 0.7,
     ["hoist_encoder_state", "trolley_encoder_state", "hoist_motor_temp_c", "thermistor_state", "brake_supply",
      "sts_hoist_motor_current", "sts_hoist_duty_state"]),
    ("sts_load_screen", "Load and spreader screen in the crane monitoring system", "monitoring_screen", 0.1, 0.7,
     ["hoist_load_t", "load_cell_state", "landed_signal", "twistlock_feedback", "telescope_signal", "spreader_link",
      "spreader_hyd_pressure_bar"]),
    ("sts_safety_screen", "Safety and interlock screen in the crane monitoring system", "monitoring_screen", 0.1, 0.7,
     ["slack_rope_switch", "rail_clamp_state", "gantry_skew_state", "boom_latch_signal", "estop_chain", "wind_speed_ms",
      "network_state", "remote_io_power", "sts_gantry_permit", "sts_trolley_on_boom_permit"]),
    ("sts_brake_walkround", "Hoist brake inspection from the machinery house walkway", "external_visual", 0.4, 0.5,
     ["brake_thruster_state", "brake_lining_mm", "sts_hoist_brake_temp"]),
    ("sts_rope_walkround", "Rope, sheave and drum inspection", "external_visual", 0.5, 0.5,
     ["rope_condition", "rope_seating", "spreader_level", "boom_rope_state", "trolley_rope_tension"]),
    ("sts_spreader_walkround", "Spreader inspection on the ground", "external_visual", 0.4, 0.5,
     ["twistlock_movement", "spreader_oil_level", "telescope_motion", "valve_coil_state",
      "sts_spreader_pump_state", "sts_landing_pin_by_eye"]),
    ("sts_trolley_walkround", "Trolley, festoon and rail inspection", "external_visual", 0.5, 0.5,
     ["festoon_condition", "trolley_wheel_condition", "motor_blower_state"]),
    ("sts_gantry_walkround", "Gantry, cable reel and quay-level inspection", "external_visual", 0.4, 0.5,
     ["gantry_brake_state", "anticollision_sensor", "cable_reel_tension", "slipring_condition", "cable_guide_state",
      "anemometer_state", "boom_latch_by_eye"]),
    ("sts_power_screen", "Power supply screen in the crane monitoring system", "monitoring_screen", 0.1, 0.7,
     ["sts_hv_supply_state", "sts_transformer_temp_c", "sts_ups_state", "sts_control_24v", "sts_dc_precharge_state",
      "sts_brake_resistor_state", "sts_dc_bus_state"]),
    ("sts_system_screen", "Control system and cabin screen in the crane monitoring system", "monitoring_screen", 0.1, 0.7,
     ["sts_plc_state", "sts_io_module_state", "sts_joystick_state", "sts_seat_switch", "sts_cabin_level_state",
      "sts_fire_panel_state"]),
    ("sts_motion_screen", "Limits and positions screen in the crane monitoring system", "monitoring_screen", 0.1, 0.7,
     ["sts_hoist_limit_state", "sts_hoist_position_sync", "sts_trolley_limit_state", "sts_boom_limit_state",
      "sts_boom_encoder_state", "sts_storm_pin_state", "sts_gantry_motor_state", "sts_snag_state", "sts_snag_pressure_bar",
      "sts_tls_position_signal", "sts_gearbox_oil_temp_c", "sts_lube_pump_state", "sts_gantry_motor_current"]),
    ("sts_machinery_walkround", "Machinery house and electrical room inspection from the walkways", "external_visual",
     0.5, 0.5,
     ["sts_hoist_drive_cooling", "sts_trolley_brake_state", "sts_trolley_coupling_state", "sts_boom_brake_state",
      "sts_gearbox_oil_level", "sts_gearbox_vibration", "sts_gearbox_oil_condition", "sts_motor_coupling_state",
      "sts_drum_coupling_wear", "sts_coupling_alignment", "sts_mh_fan_state", "sts_mh_filter_state",
      "sts_eroom_aircon_state", "sts_transformer_fan_state", "sts_lube_reservoir", "sts_lube_line_state",
      "sts_mh_temp_state", "sts_eroom_temp_state", "sts_bearing_grease_state", "sts_gearbox_plug_record"]),
    ("sts_structure_walkround", "Structure, elevator, lighting and backreach inspection", "external_visual", 0.5, 0.5,
     ["sts_aviation_light_state", "sts_floodlight_state", "sts_elevator_door_state", "sts_elevator_safety_state",
      "sts_elevator_cable_state", "sts_tls_cylinder_state", "sts_snag_cylinder_state", "sts_gantry_wheel_state"]),
    ("sts_operator_account", "Operator's account and the fault history list", "digital_record", 0.1, 0.7,
     ["sts_fault_moment", "sts_fault_onset", "sts_fault_course", "sts_signal_dropout",
      "sts_trolley_stop_accuracy", "sts_spreader_landing_contact"]),
]


def cause(name, title, part, freq, abnormal, normal, signs, proc, steps, pre, parts=None, tools=None, minutes=None,
          verify=None, leads_to=None):
    """abnormal: [(key, op, value)] or [(key, op, value, "weak")] ; normal: [key] ; leads_to: [(name of another
    cause of this model, why)].

    A reading that only this cause shows is strong (the default). A reading that other causes show too is "weak":
    it supports the cause but does not settle it.

    parts, tools, minutes (typical job time), verify (checks after the repair) and leads_to are optional and are
    written only when given."""
    conds = [{"key": a[0], "cell": "ABNORMAL", "op": a[1], "value": a[2], "strength": (*a, "strong")[3],
              "exclusive": False} for a in abnormal] + [{"key": k, "cell": "NORMAL"} for k in normal]
    extra = {"parts": parts, "tools": tools, "minutes": minutes, "verify": verify,
             "leads_to": leads_to and [{"cause": c, "why": why} for c, why in leads_to]}
    return {"name": name, "title": title, "frequency": freq, "conditions": conds, "component": part, "signs": signs,
            "procedure": {"title": proc, "steps": steps, "preconditions": pre},
            **{k: v for k, v in extra.items() if v}}


FAULTS = [
    ("HB01", "Hoist brake fault", [
        cause("thruster_failed", "Hoist brake thruster not lifting", "Hoist brake", "occasional",
              [("brake_thruster_state", "in", ["no_stroke", "leaking", "partial_stroke"]),
               ("sts_fault_moment", "eq", "at_once_on_command", "weak"),
               ("sts_hoist_brake_temp", "eq", "hot", "weak"), ("sts_hoist_motor_current", "eq", "high", "weak")],
              ["brake_supply", "brake_lining_mm"],
              "One brake stays closed while the other opens; oil under the thruster; the hoist trips at once on a "
              "command; a hot smell from the brake disc.",
              "Replace the hoist brake thruster",
              ["Confirm the brake holds the load with the spreader landed", "Disconnect and remove the thruster",
               "Fit the replacement and set the stroke to the mark on the brake arm",
               "Test release and closing ten times without load, then with a light container"], [PERMIT, LOTO, GROUND],
              parts=["Brake thruster with the same stroke and thrust as the plate on the brake",
                     "Thruster pivot pins and split pins"],
              tools=["Brake spring caging tool", "Spanner set", "Steel rule"],
              minutes=120,
              verify=["The thruster reaches full stroke within one second and the shoes clear the disc on both sides",
                      "The brake holds a rated test load for five minutes with no creep"],
              leads_to=[("lining_worn", "A brake that only partly opens drags on the disc and wears the lining quickly.")]),
        cause("brake_switch_misadjusted", "Hoist brake limit switch out of adjustment", "Hoist brake", "common",
              [("brake_status", "eq", "mismatch")], ["brake_thruster_state", "brake_supply", "brake_lining_mm"],
              "The brake opens and closes normally by eye; the fault comes and goes; it began after a repair on that "
              "assembly; it often follows a hard stop.",
              "Adjust the hoist brake limit switch",
              ["Watch the brake open and confirm full stroke by eye", "Reset the switch cam so it changes state at full stroke",
               "Tighten and mark the cam", "Cycle the brake ten times and confirm the signal follows every time"],
              [PERMIT, LOTO, GROUND],
              parts=["Limit switch with roller lever, only if the old one is damaged"],
              tools=["Feeler gauge", "Small spanners", "Paint marker"],
              minutes=40,
              verify=["The brake-open signal follows the brake on ten cycles in a row",
                      "No hoist brake fault in the fault history after one hour of work"]),
        cause("lining_worn", "Hoist brake lining worn", "Hoist brake", "occasional",
              [("brake_lining_mm", "lt", 5), ("sts_hoist_brake_temp", "eq", "hot", "weak"),
               ("sts_fault_moment", "eq", "when_lowering", "weak"),
               ("sts_fault_course", "eq", "grew_slowly", "weak")], ["brake_supply"],
              "The load runs on and creeps after stopping; it shows mostly when lowering; brake wear warning; scoring "
              "or blue marks on the disc.",
              "Replace the hoist brake linings",
              ["Measure both linings and the disc", "Replace the linings as a pair", "Bed in with light stops as the brake maker describes",
               "Reset the wear switch and record the new thickness"], [PERMIT, LOTO, GROUND],
              parts=["Brake lining set, one pair per brake", "Lining fixing screws"],
              tools=["Vernier caliper", "Torque wrench 40–200 Nm", "Brake spring caging tool"],
              minutes=180,
              verify=["New lining thickness recorded and above 5 mm on both shoes",
                      "Air gap about 1 mm and equal on both sides with the brake open",
                      "The brake holds a rated test load for five minutes with no creep"],
              leads_to=[("brake_switch_misadjusted", "As the lining wears, the brake stroke grows and the switch cam no longer changes state at full stroke.")]),
        cause("brake_supply_lost", "Hoist brake supply missing", "Hoist brake", "rare",
              [("brake_supply", "eq", "absent"), ("sts_fault_moment", "eq", "at_once_on_command", "weak"),
               ("sts_fault_course", "eq", "sudden", "weak")], ["brake_lining_mm", "sts_hoist_brake_temp"],
              "Both hoist brakes stay closed; no click from the brake when the motion is commanded; the hoist trips "
              "at once on a command; it happens suddenly, not gradually.",
              "Restore the hoist brake supply",
              ["Check the brake supply breaker and fuse", "Check the brake contactor pulls in on command",
               "Replace the failed part", "Test release without load"], [PERMIT, LOTO, GROUND],
              parts=["Brake supply fuse", "Brake contactor"],
              tools=["Multimeter", "Insulated screwdrivers"],
              minutes=60,
              verify=["Brake supply shows present on the drive screen",
                      "Both hoist brakes open together on a hoist command without load"]),
    ]),
    ("HL02", "Hoist overload", [
        cause("overweight_container", "Container heavier than the rated load", "Hoist load path", "common",
              [("hoist_load_t", "gt", 65), ("sts_hoist_motor_current", "eq", "high", "weak")], ["load_cell_state"],
              "Trips as the container leaves the ground or the ship; the same container trips every time; other "
              "containers lift normally.",
              "Set the overweight container aside",
              ["Land the container", "Report the measured weight to the control room", "Do not lift it again with this crane mode",
               "Continue with the next container and confirm normal readings"], [GROUND],
              tools=["Radio to the control room"],
              minutes=15,
              verify=["The next container lifts with a load reading below 65 t"]),
        cause("load_cell_drift", "Load cell reading drifting", "Load cell", "occasional",
              [("load_cell_state", "eq", "drifting"), ("sts_fault_onset", "eq", "rain_or_washing", "weak")], [],
              "The empty spreader does not read close to its own weight; the reading changes with temperature or "
              "after rain; overload trips on containers known to be light.",
              "Recalibrate the load cells",
              ["Hang the empty spreader free and note each load cell", "Zero and calibrate with the test weight",
               "Replace a cell that will not hold calibration", "Lift a container of known weight to confirm"], [PERMIT, WIND],
              parts=["Load cell, only if one will not hold calibration"],
              tools=["Certified test weight", "Key for the calibration menu"],
              minutes=120,
              verify=["The empty spreader reads within 0.5 t of its marked weight",
                      "The test weight reads within 1 % on a lift"]),
        cause("load_cell_cable", "Load cell cable or connector damaged", "Load cell", "occasional",
              [("load_cell_state", "eq", "no_signal"), ("sts_fault_moment", "eq", "with_trolley_travel", "weak")], [],
              "The load reading drops to nothing or jumps to full scale; worse when the trolley moves; one corner "
              "reads nothing.",
              "Repair the load cell cable",
              ["Find the corner with no signal", "Inspect the cable and plug for crushing and water", "Replace the cable or plug",
               "Check zero and lift a container of known weight"], [PERMIT, LOTO, HEIGHT],
              parts=["Load cell cable with moulded plug", "Cable glands and ties"],
              tools=["Multimeter", "Insulation tester", "Side cutters and crimp tool"],
              minutes=90,
              verify=["All four corners show a steady signal while the trolley travels the full length",
                      "The empty spreader reads within 0.5 t of its marked weight"]),
    ]),
    ("HS03", "Hoist speed feedback fault", [
        cause("hoist_encoder_coupling", "Hoist encoder coupling loose", "Hoist encoder", "occasional",
              [("hoist_encoder_state", "eq", "jumping"), ("sts_fault_moment", "eq", "when_lowering", "weak")],
              ["hoist_motor_temp_c"],
              "The hoist jerks or hunts at steady speed; it shows mostly when lowering; a ticking sound from the "
              "motor non-drive end.",
              "Re-fit the hoist encoder coupling",
              ["Remove the encoder cover", "Check the coupling and its grub screws", "Replace a worn coupling and tighten to the mark",
               "Run the hoist slowly up and down and confirm a steady speed reading"], [PERMIT, LOTO, GROUND],
              parts=["Encoder coupling", "Grub screws and thread-locking compound"],
              tools=["Hex key set", "Torque screwdriver", "Dial gauge with magnetic base"],
              minutes=60,
              verify=["Speed reading steady at slow and at full speed in both directions",
                      "Encoder shaft run-out below 0.05 mm"],
              leads_to=[("hoist_position_ref_lost", "A slipping coupling puts the encoder position out of step with the geared limit switch.")]),
        cause("hoist_encoder_supply", "Hoist encoder cable or supply failed", "Hoist encoder", "rare",
              [("hoist_encoder_state", "eq", "no_signal"), ("sts_fault_moment", "eq", "at_once_on_command", "weak"),
               ("sts_fault_onset", "eq", "rain_or_washing", "weak")], [],
              "The hoist will not move at all; the hoist trips at once on a command; it started after rain or "
              "washing; work in the machinery house can disturb the cable in the same way.",
              "Repair the hoist encoder connection",
              ["Check the encoder plug for water and bent pins", "Check the supply at the drive terminal",
               "Replace the cable or the encoder", "Run the hoist slowly and confirm the speed reading"], [PERMIT, LOTO, GROUND],
              parts=["Encoder cable with plug", "Hoist encoder"],
              tools=["Multimeter", "Hex key set"],
              minutes=90,
              verify=["Encoder supply within 5 % of its rated voltage at the drive terminal",
                      "Speed reading steady at slow speed in both directions"]),
    ]),
    ("HM04", "Hoist motor overtemperature", [
        cause("blower_stopped", "Hoist motor blower not running", "Hoist motor", "occasional",
              [("motor_blower_state", "eq", "stopped"), ("hoist_motor_temp_c", "gt", 120, "weak"),
               ("sts_fault_moment", "eq", "after_heavy_lifts", "weak")], ["thermistor_state"],
              "The blower is still and silent; the motor is hot to stand near; no air moves at the outlet; it trips "
              "after a run of heavy lifts and clears after a wait.",
              "Restore the hoist motor blower",
              ["Check the blower breaker and overload", "Check the blower turns freely by hand", "Replace the blower motor if seized",
               "Run the hoist and confirm the winding temperature falls"], [PERMIT, LOTO, GROUND],
              parts=["Blower motor", "Blower overload relay"],
              tools=["Multimeter", "Clamp meter", "Spanner set"],
              minutes=90,
              verify=["Strong air flow at the blower outlet",
                      "Blower current within the plate value on all three phases",
                      "Winding temperature falls below 120 C and keeps falling at rest"]),
        cause("blower_airflow_weak", "Hoist motor blower filter blocked", "Hoist motor", "common",
              [("motor_blower_state", "eq", "weak_airflow"), ("hoist_motor_temp_c", "gt", 120, "weak"),
               ("sts_fault_moment", "eq", "hot_afternoons", "weak")], ["thermistor_state"],
              "The blower runs but little air comes out; the inlet filter is caked with dust and salt; it comes on "
              "hot afternoons.",
              "Clean the hoist motor blower filter",
              ["Remove the inlet filter", "Clean or replace it", "Clear the air path of dust",
               "Run the hoist and confirm the winding temperature falls"], [PERMIT, LOTO],
              parts=["Blower inlet filter mat"],
              tools=["Vacuum cleaner", "Soft brush"],
              minutes=30,
              verify=["Strong air flow at the blower outlet",
                      "Winding temperature stays below 120 C through twenty lifts"]),
        cause("thermistor_fault", "Hoist motor thermistor circuit open", "Hoist motor", "rare",
              [("thermistor_state", "in", ["open_circuit", "short_circuit"])], ["motor_blower_state"],
              "The fault appears with a cold motor, even at the start of a shift; the reading on the screen does not "
              "move; the temperature shown is impossible for a cold motor.",
              "Repair the hoist motor thermistor circuit",
              ["Measure the thermistor at the motor terminal box", "Check the cable to the drive", "Repair the cable or switch to the spare thermistor",
               "Confirm a plausible temperature reading"], [PERMIT, LOTO, GROUND],
              parts=["Thermistor cable", "Terminal block"],
              tools=["Multimeter (never an insulation tester on a thermistor)", "Insulated screwdrivers"],
              minutes=60,
              verify=["A cold motor reads close to the machinery house temperature",
                      "The reading rises smoothly during ten lifts"]),
        cause("hoist_duty_heavy", "Hoist worked beyond its duty cycle", "Hoist motor", "occasional",
              [("sts_hoist_duty_state", "eq", "above_rating"), ("hoist_motor_temp_c", "gt", 120, "weak"),
               ("sts_fault_moment", "eq", "after_heavy_lifts", "weak")], ["motor_blower_state", "thermistor_state"],
              "A long run of heavy containers without pause; the motor is hot to stand near; it trips after a run of "
              "heavy lifts and clears after a wait; the blower is running and clean.",
              "Let the hoist motor cool and review the work plan",
              ["Park the spreader and let the blower run", "Wait until the winding temperature is back in the normal range",
               "Tell the control room about the heavy sequence", "Resume and watch the temperature"], [GROUND],
              tools=["Radio to the control room"],
              minutes=30,
              verify=["Winding temperature back below 100 C before work resumes"]),
    ]),
    ("RP05", "Hoist rope fault", [
        cause("slack_rope_on_landing", "Rope went slack on landing", "Hoist rope", "common",
              [("slack_rope_switch", "eq", "tripped"), ("sts_fault_onset", "eq", "knock_or_hard_landing", "weak")],
              ["rope_condition", "rope_seating"],
              "Happens when landing on a container or the quay; the ropes hang loose for a moment; nothing looks "
              "damaged; it follows a knock or a hard landing.",
              "Reset after a slack rope trip",
              ["Raise slowly until all four ropes carry load", "Walk the rope path and confirm every rope is in its groove",
               "Reset the trip", "Make one slow lift and landing to confirm"], [WIND],
              tools=["Hand lamp", "Binoculars"],
              minutes=20,
              verify=["Slack rope switch shows normal",
                      "Every rope lies in its groove on the sheaves and on the drum"],
              leads_to=[("rope_off_sheave", "A slack rope can jump out of its sheave groove or cross on the drum.")]),
        cause("rope_off_sheave", "Rope out of its sheave groove or crossed on the drum", "Hoist rope", "rare",
              [("rope_seating", "in", ["off_groove", "crossed_on_drum"]), ("spreader_level", "eq", "tilted", "weak"),
               ("sts_fault_onset", "eq", "knock_or_hard_landing", "weak")], [],
              "A scraping or banging sound from the trolley or the drum; the empty spreader hangs tilted; it often "
              "follows a slack rope event.",
              "Re-seat the hoist rope",
              ["Stop all hoist motion", "Take the load off the rope with the spreader landed", "Guide the rope back into the groove with the proper tools",
               "Inspect the rope where it ran off and discard it if damaged", "Run the full hoist path slowly"],
              [PERMIT, LOTO, GROUND, HEIGHT],
              parts=["Hoist rope, only if it is damaged where it ran off"],
              tools=["Rope lever bars with soft faces", "Rope caliper", "Hand lamp"],
              minutes=150,
              verify=["Rope seated on every sheave and wound in one even layer on the drum",
                      "No broken wires or flat spots where the rope ran off",
                      "Full hoist path run at slow speed without noise"],
              leads_to=[("rope_broken_wires", "A rope that ran on a sheave rim or under a crossed turn is crushed and breaks wires.")]),
        cause("rope_broken_wires", "Hoist rope past its discard limit", "Hoist rope", "occasional",
              [("rope_condition", "in", ["broken_wires", "kinked", "corroded"])], [],
              "Broken wires that catch a rag; a kink or flat spot; rust between strands; a rope that has lost "
              "diameter near the drum crossover.",
              "Replace the hoist rope",
              ["Take the crane out of service", "Measure and record the damage against the discard criteria in the rope standard",
               "Replace the rope with the specified construction and length", "Check the rope ends and clamps",
               "Run in the new rope with light loads"], [PERMIT, LOTO, GROUND, HEIGHT],
              parts=["Hoist rope of the specified construction and length", "Rope clamps or wedge sockets"],
              tools=["Rope caliper", "Reeving winch and pilot rope", "Torque wrench 40–200 Nm"],
              minutes=480,
              verify=["Rope end fixings tightened and marked with paint",
                      "At least three turns stay on the drum with the spreader at its lowest point",
                      "The spreader hangs level after the run-in lifts"]),
        cause("rope_length_uneven", "Hoist ropes unequal in length", "Hoist rope", "occasional",
              [("sts_spreader_landing_contact", "eq", "one_end_first"), ("spreader_level", "eq", "tilted", "weak"),
               ("sts_fault_onset", "eq", "part_changed", "weak")], ["rope_condition", "rope_seating"],
              "The empty spreader hangs tilted; twistlocks reach one end of the container first; it began after rope "
              "work.",
              "Level the spreader by rope adjustment",
              ["Hang the empty spreader free in calm wind", "Measure the height of each corner", "Adjust the rope anchors or trim cylinders",
               "Repeat until the corners are level"], [PERMIT, WIND, HEIGHT],
              parts=["Shim plates for the rope anchors"],
              tools=["Measuring tape or laser distance meter", "Spirit level", "Spanner set"],
              minutes=120,
              verify=["Corner heights within 10 mm of each other with the empty spreader hanging free",
                      "All four landed signals come on together on a level container"],
              leads_to=[("landing_pin_stuck", "A tilted spreader lands one end first and bends or jams the landing pins there.")]),
    ]),
    ("SP06", "Twistlock fault", [
        cause("landing_pin_stuck", "Landing pin or its sensor stuck", "Spreader landing pin", "common",
              [("sts_landing_pin_by_eye", "eq", "dirty_or_bent"),
               ("landed_signal", "in", ["partial", "none"], "weak")], ["spreader_link", "spreader_hyd_pressure_bar"],
              "The spreader sits flat on the container but the locks will not turn; one landed light stays off; dirt, "
              "ice or a bent pin at one corner.",
              "Free the landing pin and reset its sensor",
              ["Find the corner without a landed signal", "Clean the pin and check it moves freely", "Set the sensor gap and tighten it",
               "Land on a container and confirm all four signals"], [PERMIT, LOTO, GROUND],
              parts=["Landing pin and spring", "Proximity sensor"],
              tools=["Feeler gauge", "Wire brush", "Spanner set"],
              minutes=45,
              verify=["Sensor gap about 3 mm",
                      "All four landed signals come on and go off together on three landings"]),
        cause("twistlock_sensor_moved", "Twistlock position sensor out of place", "Spreader twistlock", "common",
              [("twistlock_feedback", "eq", "one_differs"),
               ("sts_fault_onset", "eq", "knock_or_hard_landing", "weak")],
              ["twistlock_movement", "spreader_hyd_pressure_bar", "spreader_link"],
              "All four locks turn by eye, but one lock light disagrees; it follows a knock or a hard landing.",
              "Reset the twistlock position sensor",
              ["Find the corner whose signal disagrees", "Check the sensor bracket and target", "Set the gap and lock the bracket",
               "Lock and unlock ten times on a container and confirm the signals"], [PERMIT, LOTO, GROUND],
              parts=["Proximity sensor", "Sensor bracket"],
              tools=["Feeler gauge", "Spanner set", "Paint marker"],
              minutes=40,
              verify=["Sensor gap about 3 mm",
                      "Locked and unlocked signals agree on all four corners for ten cycles"]),
        cause("twistlock_jammed", "Twistlock mechanically jammed", "Spreader twistlock", "occasional",
              [("twistlock_movement", "in", ["stiff", "jammed"])], ["spreader_hyd_pressure_bar"],
              "One lock turns slowly or not at all; grinding at one corner; a bent or damaged lock; it follows a "
              "knock or a hard landing.",
              "Replace the jammed twistlock",
              ["Never force or cut a lock under load", "Land the spreader on stands", "Remove the twistlock and its linkage",
               "Fit a replacement of the same hand and grease it", "Lock and unlock ten times and confirm the signals"],
              [PERMIT, LOTO, GROUND],
              parts=["Twistlock assembly of the same hand", "Linkage pins and bushes"],
              tools=["Spreader stands", "Circlip pliers", "Grease gun", "Wear gauge for the twistlock head"],
              minutes=120,
              verify=["All four locks turn fully in under two seconds",
                      "Locked and unlocked signals agree for ten cycles",
                      "The new twistlock head passes the wear gauge"]),
        cause("spreader_pressure_low", "Spreader hydraulic pressure low", "Spreader hydraulic unit", "occasional",
              [("sts_spreader_pump_state", "eq", "runs_all_the_time"),
               ("spreader_hyd_pressure_bar", "lt", 110, "weak"),
               ("sts_fault_moment", "eq", "first_thing_in_shift", "weak")], ["spreader_oil_level", "spreader_link"],
              "All spreader functions are slow, not just the locks; the pump sounds strained and never cuts out; it "
              "is worst at the start of a shift.",
              "Restore spreader hydraulic pressure",
              ["Check the pump runs and its coupling is sound", "Check the relief valve setting against the plate",
               "Replace the pump or reset the relief valve", "Confirm pressure and cycle every spreader function"],
              [PERMIT, LOTO, GROUND],
              parts=["Spreader hydraulic pump", "Pump coupling element"],
              tools=["Pressure gauge 0–250 bar with test hose", "Hex key set"],
              minutes=120,
              verify=["Pressure holds at or above 110 bar while a function is operated",
                      "The pump stops when pressure is reached and does not run all the time"]),
        cause("spreader_oil_low", "Spreader hydraulic oil low or leaking", "Spreader hydraulic unit", "occasional",
              [("spreader_oil_level", "eq", "low"), ("spreader_hyd_pressure_bar", "lt", 110, "weak")],
              ["spreader_link"],
              "Oil on the container roof or the quay; all spreader functions are slow, not just the locks; the "
              "trouble grows during the shift; the pump sounds like it is sucking air.",
              "Find the leak and refill the spreader hydraulic oil",
              ["Find the leaking hose, fitting or cylinder", "Replace it and clean up the spilled oil",
               "Refill with the specified oil to the mark", "Bleed and cycle every spreader function"], [PERMIT, LOTO, GROUND],
              parts=["Hydraulic hose or fitting to match the leaking one",
                     "Hydraulic oil of the grade on the tank plate",
                     "Cylinder seal kit"],
              tools=["Spanner set", "Oil filling pump with filter", "Drip tray and absorbent pads"],
              minutes=90,
              verify=["Oil level at the upper mark with all cylinders retracted",
                      "No fresh oil at the repaired joint after twenty cycles"],
              leads_to=[("spreader_pressure_low", "With little oil the pump draws air and cannot hold pressure.")]),
        cause("spreader_cable_fault", "Spreader cable or connector fault", "Spreader cable", "occasional",
              [("spreader_link", "in", ["intermittent", "lost"]),
               ("landed_signal", "in", ["partial", "none"], "weak"),
               ("sts_fault_moment", "eq", "with_trolley_travel", "weak"),
               ("sts_fault_onset", "eq", "rain_or_washing", "weak"),
               ("sts_signal_dropout", "eq", "group_from_one_place", "weak")], [],
              "Several signals drop out at the same moment; worse when the trolley moves; it started after rain or "
              "washing; the connector is wet or its latch is loose.",
              "Repair the spreader cable connection",
              ["Inspect the spreader plug and socket for water and burnt pins", "Inspect the cable where it enters the basket",
               "Dry, repair or replace the plug or cable", "Confirm all spreader signals with the spreader hanging and landed"],
              [PERMIT, LOTO, GROUND],
              parts=["Spreader cable plug and socket", "Spreader cable"],
              tools=["Multimeter", "Contact cleaner", "Hot air blower"],
              minutes=90,
              verify=["Spreader link shows healthy through a full hoist and trolley cycle",
                      "Plug latch closed and its seal in place"]),
    ]),
    ("ST07", "Spreader telescope fault", [
        cause("telescope_sensor", "Telescope position sensor not seen", "Spreader telescope", "common",
              [("telescope_signal", "in", ["between_positions", "missing"])], ["telescope_motion", "spreader_link"],
              "The beams reach the stop by eye, but the size light does not come on; the crane refuses to lock.",
              "Reset the telescope position sensor",
              ["Extend to the position that is not seen", "Check the sensor and its target plate", "Set the gap and lock the bracket",
               "Change size three times and confirm each position signal"], [PERMIT, LOTO, GROUND],
              parts=["Proximity sensor", "Target plate"],
              tools=["Feeler gauge", "Spanner set"],
              minutes=40,
              verify=["Sensor gap about 3 mm", "Each size position is signalled on three size changes"]),
        cause("telescope_binding", "Telescope beams binding on worn slide pads", "Spreader telescope", "occasional",
              [("telescope_motion", "in", ["jerky", "stuck"]), ("sts_fault_course", "eq", "grew_slowly", "weak")],
              ["spreader_hyd_pressure_bar"],
              "The beams move in jerks or one side lags; squealing while telescoping; shiny wear marks on the beams; "
              "it has grown worse slowly over weeks.",
              "Replace the telescope slide pads",
              ["Support the spreader on stands", "Measure the slide pad clearance", "Replace worn pads and shim to the clearance on the plate",
               "Grease and change size three times"], [PERMIT, LOTO, GROUND],
              parts=["Slide pad set", "Shim set"],
              tools=["Feeler gauge", "Spreader stands", "Grease gun"],
              minutes=240,
              verify=["Slide pad clearance between 1 and 2 mm at every pad",
                      "Both beams move together without jerks over the full stroke"],
              leads_to=[("telescope_sensor", "Beams that stop short of the end stop are not seen by the position sensor.")]),
        cause("spreader_valve_coil", "Spreader valve coil not responding", "Spreader hydraulic unit", "rare",
              [("valve_coil_state", "eq", "no_response")], ["spreader_hyd_pressure_bar", "spreader_link"],
              "One function is dead while the others work; no click at the valve block on command.",
              "Replace the spreader valve coil",
              ["Identify the valve for the dead function", "Check the plug and measure the coil", "Replace the coil or the plug",
               "Operate the function ten times"], [PERMIT, LOTO, GROUND],
              parts=["Valve coil", "Valve plug with indicator lamp"],
              tools=["Multimeter", "Small spanners"],
              minutes=30,
              verify=["Coil resistance matches the value on its label",
                      "The function works on ten commands in a row"]),
    ]),
    ("TR08", "Trolley travel fault", [
        cause("trolley_rope_slack", "Trolley rope tension lost", "Trolley rope", "occasional",
              [("trolley_rope_tension", "eq", "slack"), ("sts_trolley_stop_accuracy", "eq", "overshoots", "weak"),
               ("sts_fault_course", "eq", "grew_slowly", "weak")], ["trolley_encoder_state"],
              "The trolley starts with a jolt; the trolley runs on past its stopping point; the rope sags on the boom "
              "and the tensioner is at the end of its travel; it has grown worse slowly over weeks.",
              "Re-tension the trolley rope",
              ["Park the trolley at the tensioning position", "Tension to the mark on the tensioner", "Inspect the rope ends and the tensioner cylinder",
               "Travel the full length slowly both ways"], [PERMIT, LOTO, BOOM, HEIGHT],
              parts=["Tensioner cylinder seal kit, if the cylinder leaks"],
              tools=["Rope tension gauge", "Spanner set"],
              minutes=120,
              verify=["Tensioner at its mid-stroke mark",
                      "The trolley starts and stops without a jolt over the full length"]),
        cause("trolley_encoder", "Trolley position signal unstable", "Trolley encoder", "occasional",
              [("trolley_encoder_state", "in", ["jumping", "no_signal"]),
               ("sts_trolley_stop_accuracy", "eq", "wrong_place")], ["trolley_rope_tension"],
              "The trolley stops short or over the wrong lane; the figure on the screen jumps while the motion itself "
              "is smooth; slowdown comes in the wrong place.",
              "Repair the trolley position feedback",
              ["Check the encoder wheel or coupling for slip", "Check the cable and plug", "Replace the faulty part",
               "Re-reference the position and travel the full length"], [PERMIT, LOTO, BOOM],
              parts=["Trolley encoder", "Encoder wheel or coupling", "Encoder cable"],
              tools=["Multimeter", "Hex key set"],
              minutes=90,
              verify=["Trolley position within 20 mm of the parking mark",
                      "Slowdown starts at the same place on three passes"]),
        cause("festoon_snag", "Festoon cable snagged or damaged", "Festoon", "occasional",
              [("festoon_condition", "in", ["snagged", "damaged"]),
               ("sts_fault_moment", "eq", "at_same_place", "weak"), ("sts_fault_onset", "eq", "strong_wind", "weak")],
              ["trolley_wheel_condition"],
              "A carrier is stuck or off its track; loops hang unevenly; it happens at the same place every time.",
              "Free and repair the festoon",
              ["Stop trolley travel", "Free the stuck carrier and check its wheels", "Replace damaged cable or carriers",
               "Travel the full length slowly and watch the loops"], [PERMIT, LOTO, BOOM, HEIGHT],
              parts=["Festoon carrier", "Festoon cable clamp", "Festoon cable"],
              tools=["Spanner set", "Insulation tester"],
              minutes=120,
              verify=["All carriers roll freely and the loops hang evenly", "No trip over three full trolley passes"],
              leads_to=[("network_connector", "A snagged festoon pulls on the network cable and loosens its plugs at the trolley.")]),
        cause("trolley_wheel_rail", "Trolley wheel flange wear or rail joint step", "Trolley wheels", "rare",
              [("trolley_wheel_condition", "in", ["flange_wear", "rail_joint_step"]),
               ("sts_fault_moment", "eq", "at_same_place", "weak")], ["trolley_rope_tension"],
              "A bang or a knock under the trolley; it happens at the same place every time; metal dust on the rail; "
              "the trolley crabs to one side.",
              "Correct the trolley rail joint or replace the wheel",
              ["Mark the place where the knock occurs", "Measure the rail joint step and the wheel flange", "Grind or shim the joint, or replace the wheel",
               "Travel the full length and listen"], [PERMIT, LOTO, BOOM, HEIGHT],
              parts=["Trolley wheel with bearings", "Rail joint shims"],
              tools=["Straightedge and feeler gauge", "Flange wear gauge", "Angle grinder", "Hydraulic jack"],
              minutes=360,
              verify=["Rail joint step below 0.5 mm",
                      "Wheel flange thickness above the wear gauge limit",
                      "No knock on three full passes"],
              leads_to=[("trolley_encoder", "Knocks at the rail joint shake the encoder wheel and its coupling loose.")]),
    ]),
    ("GA09", "Gantry travel fault", [
        cause("gantry_skew", "Gantry legs out of step", "Gantry drive", "occasional",
              [("gantry_skew_state", "eq", "skewed"), ("sts_gantry_motor_current", "eq", "one_side_high", "weak")],
              ["rail_clamp_state", "gantry_brake_state"],
              "One side arrives before the other; wheel flanges squeal on the rail; trips after a long travel; high "
              "current on one gantry drive.",
              "Square the gantry and check the drives",
              ["Travel slowly to the squaring marks", "Square the crane with the skew correction mode",
               "Compare motor currents left and right", "Inspect the lagging side's brakes and drives"], [PERMIT, WIND],
              tools=["Clamp meter", "Measuring tape"],
              minutes=60,
              verify=["Skew shows aligned at the squaring marks",
                      "Motor currents on the two sides within 10 % of each other"]),
        cause("rail_clamp_not_released", "Rail clamp not released", "Rail clamp", "common",
              [("rail_clamp_state", "in", ["clamped", "mismatch"]), ("sts_gantry_permit", "eq", "refused", "weak")],
              [],
              "The gantry will not start; one clamp is still on the rail by eye; it follows strong wind; a power dip "
              "can also leave a clamp on.",
              "Release and check the rail clamp",
              ["Check the clamp hydraulic unit and its oil", "Release the clamp and watch the jaws clear the rail",
               "Reset the clamp limit switch if the jaws are clear", "Travel a short distance each way"], [PERMIT, WIND],
              parts=["Clamp limit switch", "Hydraulic oil for the clamp unit"],
              tools=["Pressure gauge 0–250 bar with test hose", "Feeler gauge"],
              minutes=60,
              verify=["All clamps show released and the jaws clear the rail by at least 5 mm",
                      "The clamps set again when travel stops"],
              leads_to=[("gantry_motor_tripped", "Driving against a clamped rail overloads the gantry motors on that side.")]),
        cause("gantry_brake_dragging", "Gantry wheel brake dragging", "Gantry brake", "occasional",
              [("gantry_brake_state", "eq", "dragging"), ("sts_gantry_motor_current", "eq", "one_side_high", "weak")],
              ["rail_clamp_state"],
              "One bogie is hot or smells; the crane pulls to one side; high current on one gantry drive.",
              "Free the dragging gantry brake",
              ["Find the hot bogie", "Check the brake air gap and release", "Adjust or replace the brake",
               "Travel and compare temperatures after ten minutes"], [PERMIT, LOTO],
              parts=["Gantry brake friction disc", "Brake rectifier"],
              tools=["Feeler gauge", "Infrared thermometer", "Multimeter"],
              minutes=90,
              verify=["Brake air gap about 0.4 mm",
                      "After ten minutes of travel all bogies are within 15 C of each other"],
              leads_to=[("gantry_skew", "A dragging brake holds one leg back.")]),
        cause("anticollision_dirty", "Anti-collision sensor dirty or out of line", "Anti-collision sensor", "common",
              [("anticollision_sensor", "in", ["dirty", "misaligned"])], ["rail_clamp_state"],
              "The gantry slows or stops with nothing in the way; worse in rain, fog or low sun; fine after the lens "
              "is wiped.",
              "Clean and align the anti-collision sensor",
              ["Clean the lens with a soft cloth", "Check the bracket for knocks", "Align to the target on the neighbouring crane",
               "Approach the neighbour slowly and confirm the slowdown and stop distances"], [PERMIT],
              parts=["Sensor bracket"],
              tools=["Soft cloth and lens cleaner", "Spanner set", "Measuring tape"],
              minutes=30,
              verify=["Slowdown at about 10 m and stop at about 3 m from the neighbouring crane"]),
    ]),
    ("CR10", "Cable reel fault", [
        cause("reel_tension", "Cable reel tension wrong", "Cable reel", "occasional",
              [("cable_reel_tension", "in", ["slack", "over_tension"])], ["cable_guide_state"],
              "Cable lies loose on the quay or is pulled tight at the guide; the reel lags or races when the gantry "
              "changes direction.",
              "Reset the cable reel tension",
              ["Check the reel drive and its torque setting", "Check the dancer or tension arm moves freely",
               "Set the tension to the mark", "Travel both ways past the feed point and watch the cable"], [PERMIT, LOTO],
              parts=["Tension arm spring or damper"],
              tools=["Spring balance", "Spanner set"],
              minutes=90,
              verify=["The cable neither lies loose nor lifts off the quay at the feed point",
                      "The reel follows both travel directions without lag"]),
        cause("slipring_worn", "Cable reel slip rings worn", "Cable reel slip ring", "rare",
              [("slipring_condition", "in", ["worn", "arcing_marks"]),
               ("sts_fault_moment", "eq", "with_gantry_travel"),
               ("sts_signal_dropout", "eq", "several_unrelated", "weak")], [],
              "Several signals drop out at the same moment; it happens only while the gantry travels; a burnt smell "
              "or black dust in the slip ring housing.",
              "Service the cable reel slip rings",
              ["Open the housing only after isolation at the quay feed", "Inspect rings and brushes", "Replace brushes and clean or replace rings",
               "Travel both ways and watch the supply voltage"], [PERMIT, "Quay feeder isolated, earthed and locked out", HEIGHT],
              parts=["Brush set", "Brush holder springs"],
              tools=["High-voltage tester and earthing set", "Vacuum cleaner", "Steel rule"],
              minutes=240,
              verify=["Brush length above half of new", "Supply voltage steady over a full gantry travel"],
              leads_to=[("hv_phase_missing", "A burnt ring or a brush that no longer touches stops carrying one phase.")]),
        cause("cable_guide_jam", "Cable guide jammed", "Cable guide", "occasional",
              [("cable_guide_state", "eq", "jammed")], [],
              "The cable rubs or climbs out of the guide; debris in the cable slot; the guide rollers do not turn.",
              "Free the cable guide",
              ["Stop gantry travel", "Clear the slot and the rollers", "Replace seized rollers",
               "Travel both ways past the feed point"], [PERMIT, LOTO],
              parts=["Guide roller"],
              tools=["Spanner set", "Scraper"],
              minutes=45,
              verify=["Every guide roller turns by hand", "The cable runs centred in the guide in both directions"],
              leads_to=[("reel_tension", "A jammed guide holds the cable back and the reel pulls it tight.")]),
    ]),
    ("WD11", "Wind alarm", [
        cause("high_wind", "Wind above the working limit", "Site conditions", "common",
              [("wind_speed_ms", "gt", 20)], ["anemometer_state"],
              "Gusts can be felt and seen; neighbouring cranes alarm at the same time; the spreader swings without "
              "trolley motion.",
              "Secure the crane for wind",
              ["Land the container and raise the spreader", "Park at the tie-down position", "Set rail clamps, storm pins and tie-downs",
               "Wait for the control room to clear work"], [],
              tools=["Radio to the control room"],
              minutes=30,
              verify=["Rail clamps, storm pins and tie-downs all show set"],
              leads_to=[("boom_latch_not_home", "Gusts can move the boom on its latch so the hook no longer sits fully over the pin."),
                        ("rail_clamp_not_released", "Clamps set hard for a storm do not always all release afterwards.")]),
        cause("anemometer_frozen", "Anemometer not turning", "Anemometer", "occasional",
              [("anemometer_state", "eq", "frozen")], [],
              "The reading on the screen does not move; the cups are still while flags are moving; ice, salt or a "
              "worn bearing.",
              "Replace the anemometer",
              ["Compare with the neighbouring crane's reading", "Work under the site rule for a missing wind reading",
               "Replace the anemometer head", "Confirm the reading follows the neighbour's"], [PERMIT, HEIGHT, WIND],
              parts=["Anemometer head"],
              tools=["Spanner set", "Tool lanyards"],
              minutes=60,
              verify=["Reading within 2 m/s of the neighbouring crane"]),
        cause("anemometer_cable", "Anemometer signal lost", "Anemometer", "rare",
              [("anemometer_state", "eq", "no_signal"), ("sts_fault_onset", "eq", "other_work_nearby", "weak")], [],
              "The reading on the screen does not move; it shows nothing or a fixed alarm value; it started after "
              "other work was done nearby.",
              "Repair the anemometer signal",
              ["Check the junction box for water", "Check the cable along the boom", "Repair the cable or replace the transmitter",
               "Confirm the reading follows the neighbour's"], [PERMIT, HEIGHT, WIND],
              parts=["Anemometer cable", "Signal transmitter"],
              tools=["Multimeter", "Tool lanyards"],
              minutes=120,
              verify=["Reading within 2 m/s of the neighbouring crane", "Junction box dry and sealed"]),
    ]),
    ("BM12", "Boom latch fault", [
        cause("boom_latch_switch", "Boom latch limit switch not made", "Boom latch", "common",
              [("boom_latch_signal", "eq", "mismatch"), ("sts_trolley_on_boom_permit", "eq", "refused", "weak")],
              ["boom_latch_by_eye", "boom_rope_state", "sts_boom_limit_state"],
              "The latch is fully in by eye; trolley travel onto the boom is refused; the fault comes and goes; it "
              "follows boom raising and lowering.",
              "Adjust the boom latch limit switch",
              ["Confirm the latch is fully engaged by eye", "Reset the switch so it is made with the latch home",
               "Lock the adjustment", "Raise and lower the boom once and confirm the signal"], [PERMIT, LOTO, HEIGHT],
              parts=["Limit switch with roller lever"],
              tools=["Spanner set", "Paint marker"],
              minutes=45,
              verify=["The latch signal shows latched with the hook home and unlatched when it is lifted"]),
        cause("boom_latch_not_home", "Boom latch not fully engaged", "Boom latch", "rare",
              [("boom_latch_by_eye", "eq", "not_engaged"), ("sts_trolley_on_boom_permit", "eq", "refused", "weak"),
               ("sts_fault_onset", "eq", "strong_wind", "weak")], [],
              "The latch hook has not dropped over the pin; trolley travel onto the boom is refused; it follows "
              "strong wind; dirt or lack of grease on the latch.",
              "Engage and service the boom latch",
              ["Keep the trolley off the boom", "Raise the boom slightly and lower it onto the latch", "Clean and grease the latch",
               "Confirm full engagement by eye and by signal"], [PERMIT, HEIGHT, WIND],
              parts=["Latch grease"],
              tools=["Grease gun", "Wire brush"],
              minutes=60,
              verify=["The hook sits fully over the pin by eye on both sides", "The latch signal shows latched"]),
        cause("boom_rope_slack", "Boom hoist rope slack", "Boom hoist rope", "occasional",
              [("boom_rope_state", "eq", "slack")], ["boom_latch_by_eye"],
              "Loose turns on the boom hoist drum; the rope hangs in a belly with the boom down.",
              "Take up the boom hoist rope",
              ["With the boom latched, check the drum for loose turns", "Take up the slack under control",
               "Inspect the rope where it lay loose", "Raise and lower the boom once"], [PERMIT, HEIGHT, WIND],
              tools=["Rope caliper", "Hand lamp"],
              minutes=90,
              verify=["Rope wound in tight turns on the drum",
                      "Boom raised and lowered once without loose turns forming"]),
    ]),
    ("CM13", "Control and safety chain fault", [
        cause("network_connector", "Control network connector loose", "Control network", "common",
              [("network_state", "eq", "intermittent"), ("sts_signal_dropout", "eq", "several_unrelated", "weak")],
              ["remote_io_power", "sts_control_24v"],
              "Several unrelated faults appear and clear together; several signals drop out at the same moment; worse "
              "when the trolley moves; a station blinks on the network screen.",
              "Re-seat the control network connector",
              ["Find the station that drops out", "Check its plug, shield clamp and terminator", "Replace a damaged plug or cable",
               "Watch the network screen through a full work cycle"], [PERMIT, LOTO],
              parts=["Network plug", "Network cable", "Terminating resistor"],
              tools=["Network cable tester", "Small screwdrivers"],
              minutes=60,
              verify=["No station drops out on the network screen through a full work cycle"]),
        cause("remote_io_dead", "Remote I/O station without power", "Remote I/O station", "occasional",
              [("remote_io_power", "eq", "off"), ("sts_signal_dropout", "eq", "group_from_one_place", "weak"),
               ("sts_fault_course", "eq", "sudden", "weak")], [],
              "A whole group of signals is missing at once, for example everything on the trolley; no lights on the "
              "station.",
              "Restore the remote I/O station supply",
              ["Check the station breaker and supply unit", "Check for water in the cabinet", "Replace the failed supply unit",
               "Confirm all signals of that station"], [PERMIT, LOTO],
              parts=["24 V supply unit for the station"],
              tools=["Multimeter"],
              minutes=45,
              verify=["Station supply between 23 and 25 V", "All signals of the station are back"]),
        cause("estop_open", "Emergency stop pressed or its chain open", "Emergency stop chain", "common",
              [("estop_chain", "eq", "open")], ["remote_io_power"],
              "Nothing moves and control power will not come on; someone pressed a stop button, or a cable was "
              "pulled.",
              "Find and reset the open emergency stop",
              ["Ask on the radio who pressed a stop and why", "Find the open point on the safety screen",
               "Remove the reason for the stop before resetting", "Reset and test the button that was used"], [],
              tools=["Radio"],
              minutes=15,
              verify=["Emergency stop chain shows closed",
                      "The button that was used stops the crane again when tested"]),
    ]),
    ("HD14", "Main hoist drive fault", [
        cause("hoist_drive_cooling_blocked", "Hoist drive cabinet fan stopped or filter blocked", "Hoist drive", "common",
              [("sts_hoist_drive_cooling", "in", ["fan_stopped", "filter_blocked"]),
               ("sts_fault_moment", "eq", "after_heavy_lifts", "weak")], ["sts_dc_precharge_state"],
              "It trips after a run of heavy lifts and clears after a wait; the cabinet door is warm; the filter mat "
              "is grey with dust or no fan can be heard.",
              "Restore the hoist drive cabinet cooling",
              ["Switch the drive off and wait the discharge time on the cabinet label",
               "Replace the filter mats in the door and the roof outlet", "Spin each fan by hand and replace one that is stiff or noisy",
               "Vacuum dust from the heat sink fins without touching the boards", "Run the hoist and watch the drive temperature"],
              [PERMIT, LOTO, GROUND],
              parts=["Cabinet filter mats", "Cabinet fan, same size and voltage"],
              tools=["Vacuum cleaner with a plastic nozzle", "Insulated screwdrivers", "Multimeter"], minutes=60,
              verify=["Air can be felt at the roof outlet with the door closed",
                      "Drive heat sink temperature stays below 70 C through twenty lifts"]),
        cause("brake_resistor_open", "Hoist braking resistor open circuit", "Hoist braking resistor", "rare",
              [("sts_brake_resistor_state", "in", ["open_circuit", "overheated"]), ("sts_dc_bus_state", "eq", "high"),
               ("sts_fault_moment", "eq", "when_lowering", "weak")], ["sts_dc_precharge_state"],
              "The drive trips on high DC bus voltage with a heavy container, never while lifting; it shows mostly "
              "when lowering; a burnt smell or discoloured elements at the resistor bank on the machinery house roof.",
              "Replace the damaged braking resistor elements",
              ["Switch the drive off and wait the discharge time on the cabinet label", "Prove the DC bus dead at the test points",
               "Measure each resistor element and compare with the value on its plate", "Replace open or discoloured elements and burnt links",
               "Tighten the connections to 20 Nm and refit the guards", "Lower a heavy container at full speed and watch the DC bus voltage"],
              [PERMIT, LOTO, GROUND, HEIGHT],
              parts=["Braking resistor element", "Stainless connection links and bolts"],
              tools=["Multimeter", "Voltage tester rated for the DC bus", "Torque wrench 5–25 Nm"], minutes=150,
              verify=["Resistance of the whole bank within 10 % of the plate value",
                      "DC bus voltage stays below its trip level while a heavy container is lowered at full speed"]),
        cause("dc_precharge_timeout", "Hoist drive pre-charge not completing", "Hoist drive", "rare",
              [("sts_dc_precharge_state", "eq", "times_out"), ("sts_dc_bus_state", "eq", "low", "weak"),
               ("sts_fault_onset", "eq", "supply_dip_or_outage", "weak")], ["sts_hoist_drive_cooling"],
              "The drive will not become ready after control power is switched on; the main contactor never pulls in; "
              "it began after a supply dip or an outage; a long shutdown can do the same.",
              "Repair the hoist drive pre-charge circuit",
              ["Switch the drive off and wait the discharge time on the cabinet label", "Check the pre-charge fuses and resistors",
               "Check the pre-charge contactor moves freely and its auxiliary contact changes over",
               "Replace the failed part", "Switch on three times and time the pre-charge"],
              [PERMIT, LOTO, GROUND],
              parts=["Pre-charge resistor", "Pre-charge fuse", "Pre-charge contactor"],
              tools=["Multimeter", "Voltage tester rated for the DC bus", "Insulated screwdrivers"], minutes=120,
              verify=["Pre-charge completes within 5 seconds on three starts in a row",
                      "The main contactor pulls in with one clean click"]),
    ]),
    ("TD15", "Trolley drive and brake fault", [
        cause("trolley_brake_not_releasing", "Trolley brake not releasing", "Trolley brake", "occasional",
              [("sts_trolley_brake_state", "eq", "not_releasing"),
               ("sts_fault_moment", "eq", "at_once_on_command", "weak")], ["sts_trolley_coupling_state"],
              "The motor hums and trips on overload without moving; no click from the brake when the motion is "
              "commanded; a hot smell from the brake disc; the trolley can be forced to crawl a short way.",
              "Restore the trolley brake release",
              ["Measure the coil and the rectifier output with the brake commanded open", "Replace the rectifier or the coil that has failed",
               "Set the air gap to 0.4 mm with the feeler gauge", "Travel the full length slowly both ways"],
              [PERMIT, LOTO, BOOM],
              parts=["Brake rectifier", "Brake coil"], tools=["Multimeter", "Feeler gauge", "Spanner set"], minutes=90,
              verify=["The brake clicks open on every travel command", "Air gap between 0.3 and 0.5 mm all round",
                      "Brake housing no more than warm after ten full passes"],
              leads_to=[("trolley_brake_lining_worn", "Driving through a closed brake burns the lining away.")]),
        cause("trolley_brake_lining_worn", "Trolley brake lining worn", "Trolley brake", "occasional",
              [("sts_trolley_brake_state", "eq", "lining_worn"),
               ("sts_trolley_stop_accuracy", "eq", "overshoots", "weak"),
               ("sts_fault_course", "eq", "grew_slowly", "weak")], ["sts_trolley_coupling_state"],
              "The trolley runs on past its stopping point; the container swings more at the end of travel; the wear "
              "mark on the brake is reached; it has grown worse slowly over weeks.",
              "Replace the trolley brake friction disc",
              ["Park the trolley and chock its wheels", "Remove the brake cover and measure the friction disc",
               "Replace the disc if it is thinner than 8 mm", "Set the air gap to 0.4 mm",
               "Make ten stops from full speed and compare the stopping distance with the mark on the girder"],
              [PERMIT, LOTO, BOOM],
              parts=["Trolley brake friction disc", "Brake cover seal"],
              tools=["Vernier caliper", "Feeler gauge", "Wheel chocks", "Torque wrench 5–25 Nm"], minutes=120,
              verify=["Friction disc thickness recorded and above 8 mm", "Stopping distance from full speed within the mark on the girder"],
              leads_to=[("trolley_limit_struck", "With a longer stopping distance the trolley overruns and strikes the end limit switch.")]),
        cause("trolley_coupling_worn", "Trolley drive coupling worn", "Trolley drive", "occasional",
              [("sts_trolley_coupling_state", "in", ["backlash", "element_broken"])], [],
              "A clunk each time the motion starts or reverses; rubber crumbs under the coupling guard; the trolley "
              "shudders at low speed.",
              "Replace the trolley drive coupling element",
              ["Remove the coupling guard", "Mark both halves and check the play by hand", "Replace the elastic element and any hub with worn claws",
               "Check the alignment with a straightedge on four sides", "Refit the guard and travel both ways"],
              [PERMIT, LOTO, BOOM],
              parts=["Coupling elastic element", "Coupling hub"], tools=["Straightedge and feeler gauge", "Hex key set", "Puller"],
              minutes=120,
              verify=["No play by hand between the coupling halves", "Gap between the halves equal within 0.2 mm all round",
                      "No clunk on ten starts and reversals"]),
    ]),
    ("BH16", "Boom hoist drive and brake fault", [
        cause("boom_brake_not_releasing", "Boom hoist emergency brake not releasing", "Boom hoist brake", "occasional",
              [("sts_boom_brake_state", "eq", "not_releasing"),
               ("sts_fault_moment", "eq", "at_once_on_command", "weak")], ["sts_boom_encoder_state"],
              "The boom will not leave its rest or its latch; the motor hums and trips on overload without moving; "
              "the calipers on the drum flange stay closed.",
              "Restore the boom hoist emergency brake release",
              ["Check the oil level and the pressure of the brake hydraulic unit", "Check the release valve operates on command",
               "Replace a failed valve coil or top up and bleed the unit", "Release and apply the brake five times with the boom latched"],
              [PERMIT, LOTO, BOOM, HEIGHT],
              parts=["Brake release valve coil", "Hydraulic oil of the grade on the unit plate"],
              tools=["Pressure gauge 0–250 bar with test hose", "Multimeter", "Spanner set"], minutes=120,
              verify=["Release pressure at or above 140 bar", "Both calipers clear the drum flange by about 1 mm when released",
                      "The brake applies in under one second when the command is removed"]),
        cause("boom_brake_slipping", "Boom hoist brake slipping", "Boom hoist brake", "rare",
              [("sts_boom_brake_state", "eq", "slipping")], ["sts_boom_encoder_state"],
              "A raised boom sinks slowly over a shift; oil or grease on the brake disc; the boom angle changes with "
              "the drive switched off.",
              "Clean or replace the boom hoist brake pads",
              ["Lower the boom onto its rest or latch it up before any work on the brake", "Find and stop the source of oil on the disc",
               "Degrease the disc and replace contaminated or worn pads as a set", "Set the pad clearance to 1 mm",
               "Hold the boom at 45 degrees for ten minutes and watch the angle"],
              [PERMIT, LOTO, BOOM, HEIGHT],
              parts=["Brake pad set", "Brake cleaner"], tools=["Vernier caliper", "Feeler gauge", "Torque wrench 40–200 Nm"],
              minutes=180,
              verify=["Pad thickness recorded and above 6 mm", "Boom angle changes by less than 0.1 degree in ten minutes with the drive off"],
              leads_to=[("boom_limit_not_made", "A boom that sinks off its upper position leaves the boom-up limit switch.")]),
        cause("boom_angle_signal", "Boom angle signal unstable", "Boom angle encoder", "occasional",
              [("sts_boom_encoder_state", "in", ["jumping", "no_signal"])], [],
              "The figure on the screen jumps while the motion itself is smooth; slowdown comes in the wrong place; "
              "the boom stops before its rest.",
              "Repair the boom angle encoder",
              ["Check the encoder coupling at the boom hinge", "Check the plug and the cable in the hinge loop",
               "Replace the worn or wet part", "Set the angle to zero with the boom on its rest and raise it once fully"],
              [PERMIT, LOTO, BOOM, HEIGHT],
              parts=["Boom angle encoder", "Encoder coupling", "Encoder cable"], tools=["Hex key set", "Multimeter", "Digital angle gauge"],
              minutes=120,
              verify=["Screen angle within 0.5 degree of the angle gauge at rest and fully raised",
                      "Angle changes smoothly through one full raise and lower"]),
    ]),
    ("GD17", "Gantry drive and storm anchor fault", [
        cause("storm_pin_not_raised", "Storm pin not raised", "Storm pin", "common",
              [("sts_storm_pin_state", "eq", "lowered"), ("sts_gantry_permit", "eq", "refused", "weak")],
              ["sts_gantry_motor_state"],
              "The gantry will not start; it shows after a storm stand-by or a shift change; one pin still sits in "
              "its quay socket; the pin lever is in the down position.",
              "Raise and secure the storm pin",
              ["Walk both sides and find the pin that is down", "Clean sand and rust from the socket and the pin",
               "Raise the pin and fit its keeper", "Grease the pin and check the pin-up switch is made"],
              [PERMIT],
              parts=["Pin keeper and chain"], tools=["Grease gun", "Wire brush", "Lever bar"], minutes=30,
              verify=["All storm pins show raised", "Each pin moves freely by hand over its full stroke"]),
        cause("storm_pin_switch", "Storm pin limit switch not made", "Storm pin", "occasional",
              [("sts_storm_pin_state", "eq", "mismatch"), ("sts_gantry_permit", "eq", "refused", "weak"),
               ("sts_fault_onset", "eq", "rain_or_washing", "weak")], ["sts_gantry_motor_state"],
              "The gantry will not start; every pin is up and kept by eye, but the screen shows one neither up nor "
              "down; it started after rain or washing; a knock from a vehicle can do the same.",
              "Adjust or replace the storm pin limit switch",
              ["Confirm by eye that the pin is fully up and kept", "Check the switch lever, its roller and the cable gland",
               "Set the switch so it changes over in the last 10 mm of pin travel", "Replace a switch with water inside",
               "Lower and raise the pin three times and watch the signal"],
              [PERMIT, LOTO],
              parts=["Limit switch with roller lever", "Cable gland"], tools=["Small spanners", "Multimeter", "Paint marker"], minutes=45,
              verify=["The signal follows the pin on three lower and raise cycles", "Switch housing dry and its gland tight"]),
        cause("gantry_motor_tripped", "One gantry motor not driving", "Gantry drive", "occasional",
              [("sts_gantry_motor_state", "eq", "one_not_driving"),
               ("sts_gantry_motor_current", "eq", "one_side_high", "weak")], ["sts_storm_pin_state"],
              "The crane travels slowly and the other motors on that corner run hot; one motor fan is still while its "
              "neighbours spin; a motor protection switch is out in the gantry cabinet.",
              "Find and restore the gantry motor that is not driving",
              ["Find the tripped motor protection switch and note which motor it feeds", "Measure the motor windings and their insulation to earth",
               "Turn the motor by hand with its brake released to check for a seized bearing or gearbox",
               "Replace the motor or free the mechanical fault", "Reset and compare the currents of all motors on that corner"],
              [PERMIT, LOTO],
              parts=["Gantry motor", "Motor protection switch"], tools=["Insulation tester", "Multimeter", "Clamp meter", "Lifting sling"],
              minutes=240,
              verify=["Winding insulation above 1 megohm to earth", "Currents of the motors on one corner within 10 % of each other",
                      "No motor protection switch trips in thirty minutes of travel"],
              leads_to=[("gantry_skew", "A leg driven by fewer motors falls behind the other leg.")]),
        cause("gantry_wheel_worn", "Gantry wheel flange worn or flat-spotted", "Gantry wheels", "rare",
              [("sts_gantry_wheel_state", "in", ["flange_wear", "flat_spot"])], [],
              "A steady thump that speeds up with travel speed; bright metal flakes along the quay rail; one wheel "
              "flange looks sharp or thin.",
              "Replace the worn gantry wheel",
              ["Measure the flange thickness and the tread diameter of every wheel in the bogie", "Jack the bogie at the marked points and support it",
               "Change the wheel with its bearings as an assembly", "Check the new wheel sits square to the rail",
               "Travel the full quay length and listen"],
              [PERMIT, LOTO, WIND],
              parts=["Gantry wheel assembly with bearings", "Axle keeper plates and bolts"],
              tools=["Flange wear gauge", "Hydraulic jack 100 t and stands", "Torque wrench 200–800 Nm", "Outside caliper"], minutes=480,
              verify=["Flange thickness above 20 mm on every wheel of the bogie", "Tread diameters in one bogie within 2 mm of each other",
                      "No thump over a full travel"],
              leads_to=[("gantry_skew", "Wheels of unequal diameter make one leg travel further per turn.")]),
    ]),
    ("HV18", "High-voltage supply and transformer fault", [
        cause("hv_feeder_tripped", "Quay feeder tripped or main switch open", "High-voltage supply", "occasional",
              [("sts_hv_supply_state", "eq", "absent"), ("sts_dc_bus_state", "eq", "low", "weak"),
               ("sts_fault_course", "eq", "sudden", "weak")], ["sts_transformer_temp_c"],
              "The whole crane goes dark at once and only the battery-backed lights and screens stay on; the "
              "neighbouring cranes may still be working.",
              "Restore the high-voltage supply with the substation",
              ["Tell the control room and ask the substation for the reason of the trip", "Do not re-close before the reason is known",
               "Walk the trailing cable from the quay pit to the reel and look for damage",
               "Have the authorised person re-close the feeder", "Switch on control power and check every drive becomes ready"],
              [PERMIT],
              tools=["Radio to the control room", "Hand lamp"], minutes=60,
              verify=["High-voltage supply shows present on all three phases", "No protection relay flag left unexplained in the substation log"],
              leads_to=[("ups_on_battery", "With no supply the UPS carries the control system until its battery is empty.")]),
        cause("hv_phase_missing", "One high-voltage phase missing", "High-voltage supply", "rare",
              [("sts_hv_supply_state", "eq", "phase_missing"), ("sts_dc_bus_state", "eq", "low", "weak"),
               ("sts_fault_course", "eq", "sudden", "weak")], ["sts_transformer_temp_c"],
              "Motors growl and several drives trip on supply faults together; lights are dim or uneven; the phase "
              "voltages on the power screen are far apart.",
              "Find and replace the blown high-voltage fuse",
              ["Stop all motions and switch off the drives", "Isolate, test dead and earth the high-voltage switchgear",
               "Check all three fuses and their striker pins", "Replace all three fuses with the rating on the panel",
               "Look for the reason: a damaged cable, a wet termination or a slip ring fault", "Remove the earths and have the feeder re-closed"],
              [PERMIT, "Quay feeder isolated, earthed and locked out"],
              parts=["High-voltage fuse set of three"],
              tools=["High-voltage tester and earthing set", "Insulating gloves of the right class", "Insulation tester 5 kV"], minutes=180,
              verify=["The three phase voltages within 2 % of each other", "Insulation of the cable and transformer primary above 100 megohm",
                      "All drives become ready without a supply fault"]),
        cause("transformer_overheating", "Main transformer overheating", "Main transformer", "occasional",
              [("sts_transformer_temp_c", "gt", 100), ("sts_eroom_temp_state", "eq", "high", "weak"),
               ("sts_fault_moment", "eq", "hot_afternoons", "weak")],
              ["sts_transformer_fan_state", "sts_hv_supply_state"],
              "A transformer temperature warning; it comes on hot afternoons; the room stays hot although its fan "
              "runs; the cooling ducts are furred with dust.",
              "Clean the transformer and reduce its load until it cools",
              ["Ask the control room to slow the work until the temperature falls", "Isolate, test dead and earth the transformer",
               "Vacuum the windings and the cooling ducts from top to bottom", "Check every connection for heat marks and tighten to the plate torque",
               "Clear the room air inlets and outlets", "Re-energise and log the temperature every ten minutes for an hour"],
              [PERMIT, "Quay feeder isolated, earthed and locked out"],
              parts=["Room inlet filter mats"],
              tools=["Vacuum cleaner with a plastic nozzle", "Torque wrench 40–200 Nm", "Infrared thermometer", "High-voltage tester and earthing set"],
              minutes=240,
              verify=["Transformer temperature settles below 90 C in normal work", "No connection more than 10 C hotter than its neighbours"]),
        cause("transformer_fan_stopped", "Transformer room fan stopped", "Main transformer", "occasional",
              [("sts_transformer_fan_state", "eq", "stopped"), ("sts_eroom_temp_state", "eq", "high", "weak")],
              ["sts_hv_supply_state"],
              "The transformer room is quiet and still; no air moves at the outlet; the fan thermostat calls for "
              "cooling but nothing starts.",
              "Restore the transformer room fan",
              ["Check the fan breaker and its thermostat setting, 35 C", "Spin the fan by hand and listen to the bearings",
               "Replace the fan motor or the thermostat", "Run the fan and feel the air at the outlet grille"],
              [PERMIT, LOTO],
              parts=["Fan motor", "Room thermostat"], tools=["Multimeter", "Clamp meter", "Spanner set"], minutes=90,
              verify=["The fan starts when the thermostat is turned below room temperature", "Fan current within the plate value"],
              leads_to=[("transformer_overheating", "Without forced air the transformer cannot shed its heat under load.")]),
    ]),
    ("LV19", "Low-voltage and control power fault", [
        cause("ups_on_battery", "UPS running on battery", "Control system UPS", "occasional",
              [("sts_ups_state", "eq", "on_battery")], ["sts_control_24v"],
              "The UPS beeps every few seconds; a battery symbol on the cabin screen; the mains input light on the "
              "UPS is off while the crane supply is on.",
              "Restore the UPS input supply",
              ["Note the remaining battery time on the UPS display", "Check the UPS input breaker and the socket or terminals feeding it",
               "Reset the breaker once; if it trips again, measure the input for a short circuit", "Confirm the UPS returns to mains and starts charging"],
              [PERMIT],
              parts=["UPS input breaker"], tools=["Multimeter", "Insulated screwdrivers"], minutes=30,
              verify=["The UPS shows on mains and charging", "Battery back above 90 % before the crane is left unattended"],
              leads_to=[("plc_stopped", "When the battery runs out the PLC loses power and can stay in stop when power returns.")]),
        cause("ups_battery_end", "UPS battery at the end of its life", "Control system UPS", "occasional",
              [("sts_ups_state", "eq", "battery_fault")], ["sts_control_24v"],
              "The control system restarts at every short supply dip; the UPS shows a battery warning; the battery "
              "case is swollen or more than four years old.",
              "Replace the UPS battery set",
              ["Put the UPS in bypass as its label describes", "Disconnect and lift out the old battery set",
               "Fit the new set, same voltage and capacity, and write the date on it", "Return the UPS from bypass and run its battery test"],
              [PERMIT, LOTO],
              parts=["UPS battery set"], tools=["Insulated spanners", "Multimeter", "Battery lifting strap"], minutes=60,
              verify=["The UPS battery test passes", "The control system stays up when the UPS input is switched off for one minute"]),
        cause("control_24v_weak", "24 V control supply weak or overloaded", "24 V control supply", "occasional",
              [("sts_control_24v", "lt", 22), ("sts_signal_dropout", "eq", "several_unrelated", "weak")],
              ["sts_ups_state"],
              "Relays chatter and sensors flicker when a large valve or contactor pulls in; signals come and go in "
              "several cabinets; the supply unit is hot or its output light blinks.",
              "Find the overload and restore the 24 V supply",
              ["Measure the 24 V at the supply unit and at the furthest cabinet", "Measure the load current against the unit rating",
               "Switch the feeder breakers off one at a time to find a circuit that drags the voltage down",
               "Repair the shorted or wet circuit, or replace a supply unit that cannot hold its voltage", "Set the output to 24.5 V under load"],
              [PERMIT, LOTO],
              parts=["24 V supply unit", "Electronic feeder breaker"], tools=["Multimeter", "Clamp meter for direct current"], minutes=120,
              verify=["Between 24 and 25 V at the supply unit and above 23 V at the furthest cabinet",
                      "Load current below 80 % of the unit rating", "No dip below 23 V when the largest contactor pulls in"],
              leads_to=[("remote_io_dead", "A remote station drops out when its 24 V falls below what it needs.")]),
    ]),
    ("PL20", "PLC and I/O module fault", [
        cause("plc_stopped", "PLC in stop after a power loss", "Crane PLC", "rare",
              [("sts_plc_state", "eq", "stop"), ("sts_fault_onset", "eq", "supply_dip_or_outage", "weak")],
              ["sts_io_module_state"],
              "Every motion is refused and the screens show old values; the stop light on the PLC is lit; it began "
              "after a supply dip or an outage.",
              "Restart the PLC and find why it stopped",
              ["Read and write down the entry in the PLC diagnostic buffer", "Check the 24 V at the PLC and the memory card is seated",
               "Set the mode switch to run", "If it will not run, reload the released program from the crane's backup card",
               "Test every emergency stop and limit before work resumes"],
              [PERMIT, GROUND],
              parts=["PLC memory card with the released program", "PLC backup battery"], tools=["Service laptop with the crane project", "Multimeter"],
              minutes=60,
              verify=["The PLC shows run with no fault light", "Program version on the screen matches the released version in the crane log",
                      "Emergency stop and hoist upper limit tested and working"]),
        cause("plc_module_fault", "PLC module failed", "Crane PLC", "rare",
              [("sts_plc_state", "eq", "module_fault")], ["sts_io_module_state"],
              "One module shows a red fault light; the PLC stops again within seconds of each restart; started after "
              "lightning or water in the cabinet.",
              "Replace the failed PLC module",
              ["Read which slot is reported in the diagnostic buffer", "Switch off the rack supply",
               "Replace the module with the same type and move the front connector across", "Switch on and let the PLC load the module settings",
               "Test the signals that pass through that module"],
              [PERMIT, LOTO, GROUND],
              parts=["PLC module of the same type"], tools=["Service laptop with the crane project", "Small screwdrivers", "Earthing wrist strap"],
              minutes=90,
              verify=["No fault light on any module in the rack", "The diagnostic buffer shows no new entry after one hour of work"]),
        cause("io_module_failed", "Remote I/O module failed or unplugged", "Remote I/O module", "occasional",
              [("sts_io_module_state", "in", ["channel_fault", "module_missing"]),
               ("sts_signal_dropout", "eq", "group_from_one_place", "weak"),
               ("sts_fault_onset", "eq", "part_changed", "weak")], ["remote_io_power"],
              "A handful of signals from one place are wrong while the rest of that station works; one module shows a "
              "red fault light; a sensor cable was changed or pinched shortly before.",
              "Replace the remote I/O module or clear the shorted channel",
              ["Find the module and channel on the diagnostic screen", "Unplug the field cable of that channel and see if the fault clears",
               "Repair a shorted sensor cable, or replace the module", "Press the module fully onto its base until it clicks",
               "Operate each signal on the module and watch it on the screen"],
              [PERMIT, LOTO],
              parts=["Remote I/O module of the same type", "Sensor cable with moulded plug"], tools=["Multimeter", "Small screwdrivers"], minutes=60,
              verify=["Every module on the station shows a green light", "Each signal on the changed module follows its sensor"]),
    ]),
    ("OC21", "Operator cabin control fault", [
        cause("joystick_offset", "Joystick signal offset at rest", "Operator joystick", "occasional",
              [("sts_joystick_state", "eq", "offset"), ("sts_fault_course", "eq", "grew_slowly", "weak")],
              ["sts_seat_switch"],
              "A motion creeps with hands off the lever, or will not start because the lever is not seen at zero; the "
              "lever feels loose or does not spring back to the centre; it has grown worse slowly over weeks.",
              "Replace or re-centre the joystick",
              ["Watch the raw lever value on the diagnostic screen with hands off", "Check the return spring and the centre detent",
               "Replace the joystick unit if the value at rest is more than 2 % from zero", "Run the zero-setting routine on the screen",
               "Try every motion slowly in both directions"],
              [PERMIT, GROUND],
              parts=["Joystick unit"], tools=["Small screwdrivers", "Hex key set"], minutes=60,
              verify=["Lever value at rest within 1 % of zero on both axes", "No motion starts until the lever leaves the centre detent"]),
        cause("joystick_no_signal", "Joystick cable or plug failed", "Operator joystick", "rare",
              [("sts_joystick_state", "eq", "no_signal")], ["sts_seat_switch"],
              "One lever does nothing at all while the other lever works; the fault comes and goes when the seat is "
              "turned or slid; a plug under the armrest is loose.",
              "Repair the joystick connection",
              ["Open the armrest cover", "Check the plug latch and look for broken strands where the cable bends",
               "Replace the cable or the plug", "Move the seat through its full travel while watching the lever value"],
              [PERMIT, GROUND],
              parts=["Joystick cable with plug"], tools=["Small screwdrivers", "Multimeter", "Cable ties"], minutes=45,
              verify=["The lever value follows the lever smoothly with the seat at both ends of its travel"]),
        cause("seat_switch_open", "Seat switch not made", "Operator seat", "common",
              [("sts_seat_switch", "eq", "not_made")], ["sts_joystick_state"],
              "The levers work only when the operator sits heavily or leans back; motions cut out on a bump; common "
              "with a light operator or a new seat cushion.",
              "Adjust or replace the seat switch",
              ["Lift the seat cushion and inspect the switch and its plug", "Adjust the switch so it is made with a 40 kg weight on the seat",
               "Replace a switch that sticks or a plug with green contacts", "Never bridge the switch"],
              [PERMIT, GROUND],
              parts=["Seat switch", "Seat switch plug"], tools=["Multimeter", "Test weight 40 kg", "Small spanners"], minutes=30,
              verify=["The switch is made with 40 kg on the seat and opens when the seat is empty",
                      "All motions stop within the set delay when the operator stands up"]),
        cause("cabin_level_fault", "Cabin levelling out of position", "Operator cabin", "rare",
              [("sts_cabin_level_state", "in", ["tilted", "not_responding"])], [],
              "The cabin floor slopes or the cabin rocks when the trolley brakes; the levelling pump runs without "
              "effect; an oil streak below a cylinder.",
              "Repair the cabin levelling",
              ["Park the trolley and keep people out from under the cabin", "Check the oil level of the levelling unit and look for leaks",
               "Replace a leaking cylinder or hose and top up", "Level the cabin with the manual buttons and check the level sensor zero"],
              [PERMIT, LOTO, BOOM, HEIGHT],
              parts=["Levelling cylinder", "Hydraulic hose", "Level sensor"], tools=["Spirit level", "Spanner set", "Oil filling pump with filter"],
              minutes=180,
              verify=["Cabin floor level within 0.5 degree in both directions", "The cabin returns to level within 10 seconds of a trolley stop"]),
    ]),
    ("LT22", "Lighting and aviation light fault", [
        cause("aviation_lamp_failed", "Aviation warning lamp failed", "Aviation warning lights", "occasional",
              [("sts_aviation_light_state", "eq", "one_out")], [],
              "One red light on the boom tip or the top frame is dark at night while the others are lit; a lamp "
              "monitor message on the screen.",
              "Replace the aviation warning lamp",
              ["Report the dark light to the control room as the site rule requires", "Isolate the lighting circuit",
               "Replace the lamp unit and its seal", "Cover the light sensor to switch the lights on and count them from the quay"],
              [PERMIT, LOTO, HEIGHT, WIND],
              parts=["Aviation lamp unit", "Lens seal"], tools=["Small spanners", "Multimeter", "Tool lanyards"], minutes=90,
              verify=["Every aviation light is lit with the light sensor covered", "The lamp monitor message has cleared"]),
        cause("aviation_circuit_dead", "Aviation light circuit without supply", "Aviation warning lights", "rare",
              [("sts_aviation_light_state", "eq", "all_out"), ("sts_fault_onset", "eq", "other_work_nearby", "weak")],
              [],
              "No red light anywhere on the crane after dusk; the floodlights still work; the light sensor window is "
              "painted over, dirty or cracked; it started after other work was done nearby.",
              "Restore the aviation light circuit",
              ["Report it to the control room as the site rule requires", "Check the circuit breaker and the earth leakage switch",
               "Clean the light sensor and cover it: the lights must come on", "Replace the sensor or the contactor that does not switch"],
              [PERMIT, LOTO],
              parts=["Light sensor", "Lighting contactor"], tools=["Multimeter", "Insulation tester", "Soft cloth"], minutes=60,
              verify=["All aviation lights come on within one minute of covering the sensor", "Lights go off again in daylight"]),
        cause("floodlight_failed", "Floodlight or its driver failed", "Floodlights", "common",
              [("sts_floodlight_state", "in", ["some_out", "flickering"])], [],
              "A dark patch on the ship or the quay at night; one fitting flickers or glows weakly; water inside a "
              "fitting; it started after rain or washing.",
              "Replace the floodlight or its driver",
              ["Note which fittings are dark from the quay", "Isolate the lighting circuit", "Replace the driver, or the whole fitting if water got in",
               "Seal the cable entry and aim the fitting at its mark"],
              [PERMIT, LOTO, BOOM, HEIGHT, WIND],
              parts=["Floodlight fitting", "Lamp driver", "Cable gland"], tools=["Spanner set", "Multimeter", "Tool lanyards"], minutes=90,
              verify=["Every floodlight is lit and steady", "No dark patch on the quay lanes under the crane"]),
    ]),
    ("LB23", "Lubrication system fault", [
        cause("grease_reservoir_empty", "Grease reservoir empty", "Central lubrication", "common",
              [("sts_lube_reservoir", "eq", "empty"), ("sts_bearing_grease_state", "eq", "dry_everywhere", "weak")],
              ["sts_lube_pump_state"],
              "A low-level message that has been acknowledged for days; the follower plate sits at the bottom of the "
              "reservoir; no fresh grease collar at the bearings.",
              "Refill the grease reservoir and bleed the pump",
              ["Fill through the filler nipple with the grease on the reservoir label, never by opening the lid",
               "Open the bleed screw until grease comes without air", "Start an extra lubrication cycle",
               "Check fresh grease appears at the furthest bearing"],
              [PERMIT],
              parts=["Grease of the grade on the reservoir label"], tools=["Filling pump with clean hose", "Rags"], minutes=45,
              verify=["Reservoir level at the upper mark", "The cycle indicator pin on the last distributor moves during the extra cycle"],
              leads_to=[("drum_coupling_worn", "A drum coupling that runs without grease wears to its limit quickly.")]),
        cause("grease_pump_not_cycling", "Grease pump not cycling", "Central lubrication", "occasional",
              [("sts_lube_pump_state", "eq", "not_cycling"),
               ("sts_bearing_grease_state", "eq", "dry_everywhere", "weak")], ["sts_lube_reservoir"],
              "A lubrication cycle message on the screen; the reservoir level has not dropped for weeks; no fresh "
              "grease collar at the bearings.",
              "Restore the grease pump",
              ["Check the pump breaker and the timer setting: 4 minutes every 2 running hours", "Start a cycle by hand and listen to the motor",
               "Check the pressure at the pump outlet reaches 150 bar", "Replace a pump element or motor that does not build pressure"],
              [PERMIT, LOTO],
              parts=["Pump element", "Pump motor"], tools=["Pressure gauge 0–400 bar", "Multimeter", "Spanner set"], minutes=90,
              verify=["Outlet pressure reaches 150 bar within one cycle", "The cycle switch on the main distributor reports a full cycle"],
              leads_to=[("gantry_wheel_worn", "Wheel flanges and bearings that get no grease wear fast.")]),
        cause("grease_line_blocked", "Grease line blocked or broken", "Central lubrication", "occasional",
              [("sts_lube_line_state", "in", ["blocked", "broken_line"]),
               ("sts_bearing_grease_state", "eq", "dry_at_one_point")], ["sts_lube_reservoir"],
              "Grease drips from a pipe or lies in a heap on a walkway; the pump relief valve spits grease; one "
              "bearing is dry while its neighbours are fed.",
              "Repair the grease line or distributor",
              ["Follow the line from the dry point back to its distributor", "Replace a crushed, broken or rubbed-through line",
               "Loosen the outlets of a blocked distributor one by one to find the outlet that will not pass grease",
               "Replace the distributor or free the blocked bearing point", "Run an extra cycle and check each outlet"],
              [PERMIT, LOTO, HEIGHT],
              parts=["Grease line with fittings", "Progressive distributor"], tools=["Spanner set", "Hand grease gun", "Pipe cutter"], minutes=120,
              verify=["Every outlet of the repaired distributor gives grease in one cycle", "The relief valve stays closed through the cycle"],
              leads_to=[("trolley_wheel_rail", "A trolley wheel flange that runs dry on the rail wears quickly.")]),
    ]),
    ("GB24", "Hoist gearbox fault", [
        cause("gearbox_oil_low", "Gearbox oil low or leaking at a seal", "Hoist gearbox", "occasional",
              [("sts_gearbox_oil_level", "eq", "low")], ["sts_gearbox_oil_condition"],
              "Oil on the gearbox feet or in the drip tray; the sight glass shows air; a wet streak under the input "
              "or output shaft seal.",
              "Stop the leak and top up the gearbox oil",
              ["Clean the gearbox and find the highest wet point", "Clear the breather: a blocked breather pushes oil past the seals",
               "Replace the leaking seal or tighten the leaking cover to its torque", "Top up to the middle of the sight glass with the oil on the plate",
               "Run for thirty minutes and look again"],
              [PERMIT, LOTO, GROUND],
              parts=["Shaft seal", "Breather", "Gear oil of the grade on the plate"],
              tools=["Oil filling pump with filter", "Seal driver", "Torque wrench 40–200 Nm", "Drip tray and absorbent pads"], minutes=240,
              verify=["Oil level in the middle of the sight glass with the gearbox at rest", "No fresh oil at the repaired point after thirty minutes"],
              leads_to=[("gearbox_oil_hot", "With too little oil the gears run hot.")]),
        cause("gearbox_oil_hot", "Gearbox oil overheating", "Hoist gearbox", "occasional",
              [("sts_gearbox_oil_temp_c", "gt", 85)], ["sts_gearbox_oil_level"],
              "A gearbox temperature warning in heavy work; the housing is too hot to keep a hand on; the oil cooler "
              "fins are matted with dust or its fan is still.",
              "Restore gearbox cooling",
              ["Let the gearbox cool with the hoist at rest", "Blow the oil cooler fins clean from the clean side",
               "Check the cooler fan and the oil circulation pump run", "Replace the oil filter if its indicator shows red",
               "Resume work and log the temperature"],
              [PERMIT, LOTO, GROUND],
              parts=["Oil filter element", "Cooler fan motor"], tools=["Compressed air lance", "Infrared thermometer", "Filter strap wrench"],
              minutes=90,
              verify=["Oil temperature settles below 75 C in normal work", "Oil leaving the cooler at least 8 C cooler than oil entering it"],
              leads_to=[("gearbox_oil_degraded", "Oil that has been overheated turns dark and loses its film strength.")]),
        cause("gearbox_bearing_wear", "Gearbox bearing or gear wear", "Hoist gearbox", "rare",
              [("sts_gearbox_plug_record", "eq", "metal_flakes"),
               ("sts_gearbox_vibration", "in", ["raised", "knocking"], "weak"),
               ("sts_hoist_motor_current", "eq", "high", "weak")],
              ["sts_gearbox_oil_level", "sts_coupling_alignment"],
              "The noise or vibration grows with hoist speed; a rumble or a regular knock; the walkway trembles near "
              "the gearbox; bright flakes on the magnetic drain plug.",
              "Inspect the gearbox and plan its repair",
              ["Take the crane out of heavy work until the gearbox is inspected", "Measure vibration at each bearing housing and record it",
               "Pull the magnetic plug and take an oil sample", "Open the inspection cover and look at the tooth flanks",
               "Replace the bearing or exchange the gearbox as the findings require"],
              [PERMIT, LOTO, GROUND],
              parts=["Bearing set", "Inspection cover gasket", "Gear oil of the grade on the plate"],
              tools=["Vibration meter", "Stethoscope or listening rod", "Inspection lamp", "Oil sample bottle"], minutes=480,
              verify=["Vibration at every bearing housing below 4.5 mm/s", "No new flakes on the magnetic plug after one week",
                      "No knock at any hoist speed, with and without load"]),
        cause("gearbox_oil_degraded", "Gearbox oil contaminated or degraded", "Hoist gearbox", "occasional",
              [("sts_gearbox_oil_condition", "in", ["milky", "dark_burnt"])], ["sts_gearbox_oil_level"],
              "The oil in the sight glass is cloudy like milk or dark with a burnt smell; foam on the oil; water "
              "drops inside the filler cap.",
              "Change the gearbox oil and stop the water getting in",
              ["Drain the oil warm into a marked container", "Find how water entered: breather, cover seal or a leaking cooler",
               "Flush with a small quantity of new oil and drain again", "Fit a new filter and breather and fill to the middle of the sight glass",
               "Take a sample after one week"],
              [PERMIT, LOTO, GROUND],
              parts=["Gear oil of the grade on the plate", "Oil filter element", "Breather with drying insert"],
              tools=["Oil drain pump and container", "Oil filling pump with filter", "Oil sample bottle"], minutes=240,
              verify=["New oil clear and bright in the sight glass after one hour of running", "Water content of the one-week sample below 0.05 %"],
              leads_to=[("gearbox_bearing_wear", "Water or burnt oil no longer protects bearings and tooth flanks.")]),
    ]),
    ("CG25", "Hoist coupling fault", [
        cause("motor_coupling_worn", "Hoist motor coupling element worn", "Hoist motor coupling", "occasional",
              [("sts_motor_coupling_state", "in", ["backlash", "element_broken"])], ["sts_coupling_alignment"],
              "A clunk each time the motion starts or reverses; rubber crumbs under the coupling guard; red dust "
              "inside the guard; the brake disc on the coupling wobbles slightly.",
              "Replace the hoist motor coupling element",
              ["Remove the coupling guard", "Turn one half against the other by hand and measure the play",
               "Slide the motor back on its base and replace the elastic element", "Re-align the motor and tighten the base bolts to 400 Nm",
               "Check the brake disc run-out and refit the guard"],
              [PERMIT, LOTO, GROUND],
              parts=["Coupling elastic element", "Coupling bolts and lock nuts"],
              tools=["Dial gauge with magnetic base", "Straightedge and feeler gauge", "Torque wrench 200–800 Nm", "Jacking bolts"], minutes=240,
              verify=["No play by hand between the coupling halves", "Brake disc run-out below 0.1 mm", "No clack on ten hoist starts and reversals"],
              leads_to=[("hoist_encoder_coupling", "Backlash and vibration at the motor shake the small encoder coupling loose.")]),
        cause("drum_coupling_worn", "Hoist drum coupling worn to its limit", "Hoist drum coupling", "rare",
              [("sts_drum_coupling_wear", "eq", "at_limit")], ["sts_motor_coupling_state"],
              "The wear pointer on the drum coupling has reached its limit mark; a creak from the drum end at each "
              "start; dry or rusty grease at the coupling seal.",
              "Replace the hoist drum coupling",
              ["Take the crane out of service: this coupling carries the whole load", "Land the spreader and take the ropes off the drum or secure them",
               "Support the drum and remove the coupling", "Fit the new coupling, fill it with grease and set the wear pointer to zero",
               "Lift a test load and listen at the drum end"],
              [PERMIT, LOTO, GROUND, HEIGHT],
              parts=["Drum coupling", "Coupling seal", "Coupling grease"],
              tools=["Drum support stands", "Hydraulic puller", "Torque wrench 200–800 Nm", "Grease gun"], minutes=720,
              verify=["Wear pointer at the zero mark", "Fresh grease shows at the seal all round", "A rated test load is lifted and held without noise"]),
        cause("coupling_misaligned", "Hoist motor and gearbox out of line", "Hoist motor coupling", "rare",
              [("sts_coupling_alignment", "eq", "misaligned"), ("sts_gearbox_vibration", "eq", "raised", "weak"),
               ("sts_fault_onset", "eq", "part_changed", "weak")], [],
              "The noise or vibration grows with hoist speed; the coupling runs warm; loose or cracked paint at the "
              "motor base bolts; it began after a repair on that assembly.",
              "Re-align the hoist motor to the gearbox",
              ["Loosen the motor base bolts", "Measure the offset and the angle with dial gauges or a laser tool",
               "Shim and move the motor until both are within 0.1 mm", "Tighten the base bolts to 400 Nm in a cross pattern and measure again",
               "Mark the bolts with paint"],
              [PERMIT, LOTO, GROUND],
              parts=["Stainless shim set", "Base bolts and washers"],
              tools=["Laser alignment tool or two dial gauges", "Torque wrench 200–800 Nm", "Jacking bolts"], minutes=240,
              verify=["Offset and angular error within 0.1 mm after final tightening", "Coupling no more than warm after an hour of work"],
              leads_to=[("motor_coupling_worn", "A coupling that works at an angle chews up its elastic element."),
                        ("gearbox_bearing_wear", "Misalignment loads the gearbox input bearing sideways.")]),
    ]),
    ("MV26", "Machinery house ventilation and air conditioning fault", [
        cause("mh_fan_stopped", "Machinery house ventilation fan stopped", "Machinery house ventilation", "occasional",
              [("sts_mh_fan_state", "eq", "stopped"), ("sts_mh_temp_state", "eq", "high", "weak")],
              ["sts_mh_filter_state"],
              "The machinery house is hot and stuffy; the roof fan is silent on a warm day; a room temperature "
              "warning on the screen.",
              "Restore the machinery house fan",
              ["Check the fan breaker and overload relay", "Check the room thermostat is set to 30 C", "Turn the fan by hand and check the belt, if fitted",
               "Replace the motor, belt or thermostat", "Run the fan and feel the draught at the inlet louvres"],
              [PERMIT, LOTO],
              parts=["Fan motor", "Fan belt", "Room thermostat"], tools=["Multimeter", "Clamp meter", "Spanner set"], minutes=120,
              verify=["The fan starts when the thermostat is turned down", "Room temperature within 10 C of the outside air after one hour"],
              leads_to=[("gearbox_oil_hot", "In a house without air changes the gearbox cannot shed its heat.")]),
        cause("mh_filter_blocked", "Machinery house inlet filters blocked", "Machinery house ventilation", "common",
              [("sts_mh_filter_state", "eq", "blocked"), ("sts_mh_temp_state", "eq", "high", "weak")],
              ["sts_mh_fan_state"],
              "The machinery house is hot and stuffy; the room stays hot although its fan runs; the doors are hard to "
              "open because the fan pulls a vacuum; the inlet filter is caked with dust and salt.",
              "Change the machinery house inlet filters",
              ["Remove the filter panels one bay at a time", "Fit new panels with the air-flow arrow pointing inwards",
               "Wash the louvres and clear the drain holes", "Write the date on the panel frames"],
              [PERMIT],
              parts=["Inlet filter panels"], tools=["Vacuum cleaner", "Water hose", "Dust mask"], minutes=60,
              verify=["The doors open without effort with the fan running", "Room temperature within 10 C of the outside air after one hour"]),
        cause("eroom_aircon_failed", "Electrical room air conditioner not cooling", "Electrical room air conditioner", "occasional",
              [("sts_eroom_aircon_state", "in", ["not_cooling", "water_leak"]),
               ("sts_eroom_temp_state", "eq", "high", "weak"), ("sts_fault_moment", "eq", "hot_afternoons", "weak")],
              [],
              "The electrical room is warm and damp; water on the floor under the indoor unit; several drives warn of "
              "high cabinet temperature; it comes on hot afternoons.",
              "Restore the electrical room air conditioner",
              ["Open the room door for air and tell the control room the drives may need reduced work", "Clean the indoor filter and the outdoor coil",
               "Clear the condensate drain and its trap", "Have a certified refrigeration technician check the gas charge and compressor",
               "Set the room to 24 C and close the door"],
              [PERMIT],
              parts=["Air conditioner filter", "Condensate drain hose"], tools=["Water hose with soft spray", "Wet vacuum cleaner", "Room thermometer"],
              minutes=120,
              verify=["Room temperature between 20 and 26 C two hours after the repair", "Condensate drips outside and the floor stays dry",
                      "Air leaving the indoor unit at least 8 C colder than room air"],
              leads_to=[("plc_module_fault", "Heat and condensation in the room make electronic modules fail."),
                        ("ups_battery_end", "Batteries age quickly in a hot room.")]),
    ]),
    ("FD27", "Fire detection fault", [
        cause("fire_alarm_raised", "Fire alarm raised on the crane", "Fire detection", "rare",
              [("sts_fire_panel_state", "eq", "alarm")], [],
              "Sounders and beacons are running; the panel names a zone in the machinery house or the electrical "
              "room; smoke or a hot smell may be present.",
              "Respond to the fire alarm",
              ["Treat every alarm as real: stop work, land the load if it is safe, and leave by the marked route",
               "Call the control room and give the zone shown on the panel", "Do not use the elevator and do not open the door of the zone",
               "After the fire team clears the crane, find what set off the detector", "Reset the panel only with the supervisor's agreement"],
              [],
              tools=["Radio to the control room"], minutes=60,
              verify=["Panel back to normal with the cause written in the crane log", "Any discharged extinguisher replaced before work resumes"]),
        cause("smoke_detector_dirty", "Smoke detector dirty or failed", "Fire detection", "occasional",
              [("sts_fire_panel_state", "eq", "detector_fault")], [],
              "The fire panel beeps but no alarm sounds; a fault light and one detector named on the display; it "
              "started after other work was done nearby; grinding, welding or sweeping leaves dust in the detector.",
              "Clean or replace the smoke detector",
              ["Tell the control room the zone is under maintenance", "Twist the named detector off its base",
               "Replace it with the same type; clean detectors only as their maker allows", "Test it with test smoke and watch the panel",
               "Return the zone to normal"],
              [PERMIT, HEIGHT],
              parts=["Smoke detector of the same type"], tools=["Detector test smoke", "Detector removal pole"], minutes=30,
              verify=["The panel shows the alarm from the new detector within 30 seconds of the test smoke", "No fault light after the test is reset"]),
        cause("fire_panel_supply", "Fire panel supply or battery fault", "Fire detection", "rare",
              [("sts_fire_panel_state", "eq", "supply_fault"),
               ("sts_fault_onset", "eq", "supply_dip_or_outage", "weak")], [],
              "The power light on the panel is amber; the fire panel beeps but no alarm sounds; it beeps after every "
              "supply interruption; the standby batteries carry a date more than four years old.",
              "Restore the fire panel supply",
              ["Check the panel feeder breaker and fuse", "Measure the charger output: 27 to 28 V", "Replace both standby batteries together and date them",
               "Switch the feeder off for one minute and confirm the panel keeps running"],
              [PERMIT],
              parts=["Standby battery pair", "Panel fuse"], tools=["Multimeter", "Small screwdrivers"], minutes=45,
              verify=["Power light green", "The panel runs on its batteries for one minute with the feeder off and reports it"]),
    ]),
    ("EL28", "Elevator fault", [
        cause("elevator_door_lock", "Elevator landing door lock not made", "Elevator", "common",
              [("sts_elevator_door_state", "eq", "not_locked")], ["sts_elevator_safety_state"],
              "The car will not leave a landing; a door looks shut but can be rattled; grit in the door track or a "
              "bent lock keeper.",
              "Clean and adjust the landing door lock",
              ["Put the elevator in inspection mode", "Clean the door track and the lock keeper", "Adjust the keeper so the lock bolt enters by at least 7 mm",
               "Check the lock contact opens before the door can be pulled open", "Open and close every landing door three times"],
              [PERMIT, LOTO],
              parts=["Door lock with contact", "Door track rollers"], tools=["Steel rule", "Small spanners", "Multimeter", "Brush"], minutes=60,
              verify=["The car cannot start with any landing door unlocked", "The lock bolt enters by at least 7 mm on every landing"]),
        cause("elevator_safety_tripped", "Elevator safety gear tripped", "Elevator", "rare",
              [("sts_elevator_safety_state", "eq", "tripped")], ["sts_elevator_cable_state"],
              "The car is stuck between landings and will not move either way; it happened with a jolt on the way "
              "down; the overspeed device shows its red flag.",
              "Release the passengers and have the safety gear reset",
              ["Speak to anyone in the car and call the control room", "Bring passengers out only by the rescue procedure posted at the machine",
               "Keep the elevator locked off until the authorised elevator technician has examined rack, pinion and safety gear",
               "Reset the safety gear as its label describes", "Run empty over the full height before releasing it for use"],
              [PERMIT, LOTO, HEIGHT],
              parts=["Overspeed device seal"], tools=["Rescue kit kept at the elevator machine", "Radio"], minutes=180,
              verify=["Examination and reset entered in the elevator log", "A drop test with the test load passes",
                      "A full empty run up and down without noise or jolt"]),
        cause("elevator_cable_snagged", "Elevator trailing cable snagged", "Elevator", "occasional",
              [("sts_elevator_cable_state", "eq", "snagged"), ("sts_fault_onset", "eq", "strong_wind", "weak")], [],
              "It happens at the same place every time; the trailing cable hangs outside its basket or guides; it "
              "follows strong wind.",
              "Free and secure the elevator trailing cable",
              ["Lock the elevator off", "Free the cable and inspect its sheath over the full length", "Replace a cable with a cut or crushed sheath",
               "Straighten or replace bent cable guides", "Run the full height slowly and watch the cable from the leg platform"],
              [PERMIT, LOTO, HEIGHT, WIND],
              parts=["Trailing cable", "Cable guide"], tools=["Insulation tester", "Spanner set", "Tool lanyards"], minutes=150,
              verify=["The cable lays into its basket over the full travel", "Insulation between cores and to earth above 1 megohm"]),
    ]),
    ("TL29", "Trim, list and skew system fault", [
        cause("tls_cylinder_drifting", "Trim, list and skew cylinder leaking and drifting", "Trim, list and skew system", "occasional",
              [("sts_tls_cylinder_state", "eq", "drifting"), ("spreader_level", "eq", "tilted", "weak")],
              ["sts_tls_position_signal"],
              "The spreader slowly tilts or turns by itself and the operator corrects it again and again; an oil "
              "streak below a cylinder; the pump runs far more often than it used to.",
              "Reseal or replace the drifting cylinder",
              ["Bring all cylinders to mid-stroke and mark the rods", "After ten minutes see which rod has moved",
               "Take the rope load off that cylinder and lock it mechanically", "Replace the cylinder or its seals and holding valve",
               "Bleed the circuit and repeat the ten-minute test"],
              [PERMIT, LOTO, GROUND, HEIGHT],
              parts=["Cylinder seal kit", "Load-holding valve", "Hydraulic oil of the grade on the tank plate"],
              tools=["Steel rule and paint marker", "Pressure gauge 0–250 bar with test hose", "Spanner set", "Drip tray and absorbent pads"],
              minutes=300,
              verify=["No rod moves more than 2 mm in ten minutes under the empty spreader", "The pump rests for at least fifteen minutes between starts"],
              leads_to=[("rope_length_uneven", "A cylinder that creeps changes the rope length at one corner and the spreader hangs tilted.")]),
        cause("tls_valve_stuck", "Trim, list and skew valve not switching", "Trim, list and skew system", "occasional",
              [("sts_tls_cylinder_state", "eq", "not_moving")], ["sts_tls_position_signal"],
              "One of trim, list or skew does not answer the cabin switch while the other two work; the spreader "
              "cannot be squared to a ship that lies tilted.",
              "Replace the valve or coil of the function that does not move",
              ["Operate the function and listen for the valve", "Measure the coil and check its plug lamp", "Push the manual override: if the cylinder moves, the fault is electrical",
               "Replace the coil, or the valve if the override does nothing", "Operate all three functions to both ends"],
              [PERMIT, LOTO, GROUND, HEIGHT],
              parts=["Directional valve", "Valve coil"], tools=["Multimeter", "Hex key set", "Drip tray and absorbent pads"], minutes=90,
              verify=["Trim, list and skew each reach both ends of their range", "Each returns to the zero mark on the home command"]),
        cause("tls_position_sensor", "Trim, list and skew position sensor out of range", "Trim, list and skew system", "occasional",
              [("sts_tls_position_signal", "eq", "out_of_range"), ("sts_fault_onset", "eq", "part_changed", "weak")],
              ["sts_tls_cylinder_state"],
              "The home command leaves the spreader visibly out of square; the screen shows a cylinder position that "
              "cannot be true; it began after a repair on that assembly.",
              "Replace and zero the cylinder position sensor",
              ["Compare each rod position by steel rule with the value on the screen", "Check the sensor cable and plug of the one that disagrees",
               "Replace the sensor", "Set all cylinders to their mid-stroke marks and store the zero", "Hang the empty spreader and check it is level"],
              [PERMIT, LOTO, GROUND, HEIGHT],
              parts=["Cylinder position sensor", "Sensor cable with moulded plug"], tools=["Steel rule", "Multimeter", "Spirit level"], minutes=120,
              verify=["Screen position within 3 mm of the measured rod position on every cylinder", "The empty spreader hangs level after the home command"]),
    ]),
    ("SN30", "Snag protection fault", [
        cause("snag_event", "Snag: spreader or container caught while hoisting", "Snag protection", "rare",
              [("sts_snag_state", "eq", "tripped")], ["sts_snag_pressure_bar"],
              "A bang and a sudden hoist stop while lifting out of a ship's cell; the rope load jumped far above the "
              "container weight; the snag cylinders have let rope out.",
              "Recover from a snag and inspect the load path",
              ["Do not hoist again; lower a little to free the container if the ship's side confirms it is safe",
               "Land the load and take the crane out of service", "Inspect ropes, rope ends, sheaves, the headblock and the spreader frame for damage",
               "Reset the snag cylinders to home and check the accumulator pressure", "Lift a light container slowly before normal work"],
              [PERMIT, GROUND],
              tools=["Rope caliper", "Hand lamp", "Binoculars"], minutes=180,
              verify=["The inspection is recorded and signed by the supervisor", "Snag protection shows ready with all cylinders home",
                      "A slow test lift shows equal load on the four corners within 10 %"],
              leads_to=[("rope_broken_wires", "The shock load of a snag can break wires and deform the rope."),
                        ("snag_cylinder_not_home", "After a release the cylinders stay out until they are reset.")]),
        cause("snag_pressure_low", "Snag protection accumulator pressure low", "Snag protection", "occasional",
              [("sts_snag_pressure_bar", "lt", 180), ("sts_fault_moment", "eq", "first_thing_in_shift", "weak")],
              ["sts_snag_state"],
              "Snag protection reports not ready; it is worst at the start of a shift; the pressure falls overnight; "
              "the pump runs far more often than it used to.",
              "Restore the snag protection pressure",
              ["Check the oil level and look for leaks at the cylinders and the valve block", "Check the gas pre-charge of each accumulator: 120 bar with the oil side empty",
               "Have a trained person recharge with nitrogen only, or replace the accumulator bladder", "Start the pump and time the charge to 200 bar",
               "Watch the pressure for thirty minutes with the pump off"],
              [PERMIT, LOTO, GROUND],
              parts=["Accumulator bladder kit", "Hydraulic oil of the grade on the tank plate"],
              tools=["Nitrogen charging set with gauge", "Pressure gauge 0–400 bar", "Spanner set"], minutes=150,
              verify=["Oil pressure reaches 200 bar and the pump stops", "Pressure falls by less than 5 bar in thirty minutes with the pump off"]),
        cause("snag_cylinder_not_home", "Snag cylinder not at its home position", "Snag protection", "occasional",
              [("sts_snag_cylinder_state", "in", ["extended", "mismatch"]),
               ("spreader_level", "eq", "tilted", "weak")], ["sts_snag_pressure_bar"],
              "The hoist is limited to slow speed; one corner of the spreader hangs low; a cylinder rod behind the "
              "machinery house shows more bright metal than the others.",
              "Return the snag cylinders to home",
              ["Land the spreader so the ropes are slack", "Run the reset sequence from the maintenance panel",
               "If one cylinder does not return, check its valve and its home sensor, gap 3 mm", "Replace the faulty valve or sensor",
               "Hang the empty spreader and check it is level"],
              [PERMIT, LOTO, GROUND],
              parts=["Proximity sensor", "Valve coil"], tools=["Feeler gauge", "Multimeter", "Spanner set"], minutes=90,
              verify=["All snag cylinders show home", "Full hoist speed is available", "The empty spreader hangs level"]),
    ]),
    ("LS31", "Travel limit fault", [
        cause("hoist_limit_stuck", "Hoist end limit switch stuck or its striker moved", "Hoist limit switches", "occasional",
              [("sts_hoist_limit_state", "in", ["upper_stuck", "lower_stuck"]),
               ("sts_fault_onset", "eq", "strong_wind", "weak")], ["sts_hoist_position_sync"],
              "The hoist refuses one direction although the spreader is far from the end; the limit shows made on the "
              "screen all the time; a weight-operated switch hangs on a twisted chain; it follows strong wind.",
              "Free or replace the hoist end limit switch",
              ["Find which limit is shown as made", "Check its lever, weight, chain or striker for a jam",
               "Replace a switch that does not spring back", "Set the upper limit to stop the headblock 2 m below the trolley frame",
               "Run slowly into each limit twice"],
              [PERMIT, LOTO, GROUND, HEIGHT],
              parts=["Limit switch with lever", "Weight chain and shackle"], tools=["Measuring tape", "Small spanners", "Multimeter"], minutes=90,
              verify=["The hoist stops 2 m below the trolley frame at slow speed and still clear of it at full speed",
                      "Both limits show clear in mid-travel"]),
        cause("hoist_position_ref_lost", "Hoist position out of step with the geared limit switch", "Hoist limit switches", "occasional",
              [("sts_hoist_position_sync", "eq", "offset"), ("sts_fault_onset", "eq", "part_changed", "weak")],
              ["sts_hoist_limit_state"],
              "Slowdown comes in the wrong place; a position comparison message; it began after rope work.",
              "Re-reference the hoist position",
              ["Land the empty spreader on the quay at the reference mark", "Check the geared limit switch drive coupling or chain is tight",
               "Store the reference height on the maintenance screen", "Reset the cams of the geared limit switch to their marks",
               "Hoist to the upper slowdown and compare with the height table in the cabin"],
              [PERMIT, GROUND],
              parts=["Limit switch drive coupling"], tools=["Hex key set", "Measuring tape or laser distance meter"], minutes=60,
              verify=["Screen height within 50 mm of the measured height at the quay and at the upper slowdown",
                      "Slowdown and stop act at the heights in the cabin table"]),
        cause("trolley_limit_struck", "Trolley end limit switch struck out of place", "Trolley limit switches", "occasional",
              [("sts_trolley_limit_state", "in", ["stuck_made", "not_made_at_end"])], [],
              "The trolley is refused in one direction in the middle of the girder, or reaches the buffers without "
              "slowing; a bent switch lever or striker plate at the girder end.",
              "Reset the trolley end limit switch",
              ["Travel slowly to the end concerned and stop short of it", "Straighten or replace the striker plate and the switch lever",
               "Set the stop limit to act 1.5 m before the buffer and the slowdown 6 m before it", "Run into the limits at slow speed, then at full speed"],
              [PERMIT, LOTO, BOOM, HEIGHT],
              parts=["Limit switch with roller lever", "Striker plate"], tools=["Measuring tape", "Spanner set", "Paint marker"], minutes=90,
              verify=["From full speed the trolley stops at least 0.5 m before the buffer", "The limit shows clear everywhere between the ends"]),
        cause("boom_limit_not_made", "Boom up or down limit switch not made", "Boom limit switches", "occasional",
              [("sts_boom_limit_state", "in", ["up_not_made", "down_not_made"]),
               ("sts_trolley_on_boom_permit", "eq", "refused", "weak")], ["sts_boom_encoder_state"],
              "The boom reaches its end but the drive keeps pushing until it times out; trolley travel onto the boom "
              "is refused; the switch target at the hinge is bent.",
              "Adjust the boom end limit switch",
              ["Bring the boom to the end concerned and confirm the position by eye", "Check the switch, its target and its cable at the hinge",
               "Set the gap to 4 mm and lock the bracket", "Raise and lower the boom once fully"],
              [PERMIT, LOTO, HEIGHT, WIND],
              parts=["Proximity sensor", "Sensor bracket"], tools=["Feeler gauge", "Spanner set", "Paint marker"], minutes=60,
              verify=["Up and down limits each show made at their end and clear in between", "The boom drive stops without a time-out at both ends"]),
    ]),
]

INTRO = f"""# {MODEL} Ship-to-Shore Container Crane — Maintenance and Troubleshooting Manual

Document {MANUAL}, version {VERSION}. **Synthetic.** Written for PortLens from general crane engineering knowledge.
It describes a fictional crane. Fault codes, limits and procedures are invented and must not be used on real
equipment. It is not derived from any manufacturer's manual.

Contents: safety rules; how to use this manual; the crane's main assemblies; how fault codes are shown and read;
the monitoring screens and walk-round checks; one section per fault code; periodic inspections; routine checks.

Version 2 adds the drives, power supply, control system, cabin, lighting, lubrication, gearbox, couplings,
ventilation, fire detection, elevator, trim/list/skew, snag protection and travel limits. It also adds, for every
cause, the parts and tools, the typical time, the checks after the repair and the faults it can lead to.

Version 3 makes the causes overlap the way they do on a real crane. One symptom or one reading now belongs to
several causes, also under different fault codes, and a cause is pinned down by two or three pieces of evidence
taken together. The typical signs repeat the same sentence wherever causes present alike.

<!-- page 2 -->
## Page 2 — Safety rules that come before every procedure

1. No one works on the crane without a work permit for that job.
2. Isolate, lock out and tag before touching drives, brakes, ropes or the spreader. Each person fits their own lock.
3. Never work under a hanging load or a hanging spreader. Land it or put it on stands.
4. Never bypass a limit switch, an interlock or an emergency stop to get the crane moving.
5. Work at height only with fall protection anchored to a rated point.
6. Stop work above the wind limit on the permit. Secure the crane when the wind alarm sounds.
7. A brake, a rope or a twistlock is a single point between the load and the ground. If in doubt, take the crane
   out of service and call the maintenance supervisor.
8. High voltage is switched, tested dead and earthed only by the authorised person, with the quay feeder locked
   out. Nobody else opens the high-voltage switchgear, the transformer enclosure or the slip ring housing.
9. A drive cabinet stays live after it is switched off. Wait the discharge time on the cabinet label and prove the
   DC bus dead before touching anything inside.
10. Hydraulic accumulators, brake springs and tensioned ropes hold stored energy. Release the pressure, cage the
    spring or take the load off before loosening a fitting or a bolt.
11. Tie tools to a lanyard when working above the quay or the ship, and close off the area below.
12. On a fire alarm, stop work and leave by the marked route. Do not use the elevator.
13. Tell the control room before the crane is taken out of service and again before it is given back. The crane
    goes back to work only after the checks listed under "After the repair, confirm" have been made.

<!-- page 3 -->
## Page 3 — How to use this manual

Each fault code has its own section. A section lists the possible causes. For every cause it gives:

- **Typical signs.** What the operator or the technician usually notices.
- **Evidence.** The readings that point to this cause. A reading marked "also seen with other causes" supports
  the cause but does not settle it: it sorts the suspects into a group. The unmarked reading, or the combination
  of the marked ones, tells this cause apart from the rest of the group.
- **Procedure.** The safety checks to make before starting, and the steps. Reference values such as clearances,
  torques and pressures are written into the steps.
- **Parts and tools.** What to bring up the crane, so the job is not interrupted by a second climb.
- **Typical time.** How long the job usually takes once the crane is safe to work on. Use it for planning only.
- **After the repair, confirm.** The checks to make before the crane goes back to work.
- **Can lead to.** Other faults that this one causes if it is left alone. Look for them while you are there.

Confirm the cause with its evidence before starting the steps. If nothing fits, record what you saw and what you
did; the records manager decides whether it is added to the manual. The periodic inspections near the end of the
manual name the faults each inspection helps to prevent.

<!-- page 4 -->
## Page 4 — The crane's main assemblies

- **Structure.** Two sea-side and two land-side legs on gantry bogies, a fixed girder with a backreach over the
  quay, and a boom that is lowered over the ship and raised to let ships berth.
- **Machinery house.** On the girder behind the legs. It holds the main hoist (two motors, a gearbox, two rope
  drums, service brakes on the motor shafts), the trolley drive, the boom hoist with its emergency brake on the
  drum flange, and the central lubrication pump. A roof fan and filtered inlets ventilate it.
- **Electrical room.** Next to the machinery house, air conditioned. It holds the drive cabinets, the PLC, the
  24 V supplies and the UPS. The hoist braking resistors sit on the roof.
- **Power supply.** A high-voltage trailing cable runs from a quay pit over the cable reel and its slip rings to
  the switchgear and the main transformer, in their own room at girder level.
- **Trolley and cabin.** The trolley runs on rails along the girder and the boom, pulled by ropes from the
  machinery house. The operator cabin hangs under it and is kept level by its own hydraulic unit. A festoon
  carries power and signals to the trolley.
- **Load path.** Four hoist ropes run from the drums over sheaves at the backreach and the boom tip to the
  headblock. At the backreach they pass over the trim, list and skew cylinders, which tilt and turn the
  spreader, and the snag cylinders, which let rope out if the load catches in the ship.
- **Spreader.** A telescopic frame with four twistlocks, landing pins and its own hydraulic unit, fed by a cable
  from the trolley.
- **Gantry.** Motors with brakes in each bogie, rail clamps, storm pins and tie-downs for wind, anti-collision
  sensors towards the neighbouring cranes.
- **Access and safety systems.** An elevator in one leg, stairs in the others, fire detection in the machinery
  house and the electrical room, aviation warning lights and floodlights, an anemometer at the top.

<!-- page 5 -->
## Page 5 — How fault codes are shown and read

A fault code is two letters and two digits, for example HB01. The letters name the area (HB hoist brake, GB hoist
gearbox, HV high-voltage supply) and the digits only keep the codes in order. The code appears in three places:

1. On the fault line at the bottom of the cabin screen, with a short text, as soon as the fault acts.
2. In the fault history of the crane monitoring system, with the time, so the order of faults can be read back.
3. On the maintenance panel in the electrical room.

Read the code from the screen yourself; a code passed on by radio is often misheard. When several codes arrive
within a few seconds, the first one in the history is usually the cause and the others follow from it. A code says
which protection acted, not which part failed: one code has several possible causes, and two faults can be present
at once. If what you see on the crane does not match the code, read the code again before you start.

Warnings are shown in yellow and let the crane keep working; faults are shown in red and stop a motion. A fault is
reset from the cabin only after its cause has been removed. Do not reset the same fault more than twice without
finding the cause.

<!-- page 6 -->
## Page 6 — What the monitoring screens and walk-round checks show

The crane monitoring system has six screens that matter for fault finding. They are read from the cabin, the
electrical room or the maintenance office, without opening any equipment.

- **Drive status screen.** Speed and position signals, motor temperatures and brake supply of the main motions.
- **Load and spreader screen.** Load under the spreader and the state of the spreader's signals and hydraulics.
- **Safety and interlock screen.** Everything that can forbid a motion: emergency stops, clamps, latch, wind,
  slack rope, network and remote station health.
- **Power supply screen.** The supply from the quay to the drives: high voltage, transformer, UPS, 24 V, DC bus.
- **Control system and cabin screen.** PLC and module health, joystick and seat signals, cabin levelling, fire panel.
- **Limits and positions screen.** End limits of hoist, trolley and boom, storm pins, snag protection, and the
  gearbox and lubrication monitors.

Before any climb, ask the operator when the fault comes, what happened before it first appeared and how it has
developed, and read the fault history list. These answers are shared by several causes and sort the suspects into
groups, so they are asked first.

A walk-round check is made by eye, ear and hand from the walkways, with guards closed and nothing opened. Each
walk-round covers one area, so that one climb answers several questions: the hoist brakes; the ropes, sheaves and
drums; the spreader on the ground; the trolley, festoon and rail; the gantry and cable reel at quay level; the
machinery house and electrical room; and the structure with its elevator and lights.

<!-- page 7 -->
## Page 7 — Readings and where to take them

"""

APPENDIX = """## Appendix A — Routine checks

| Interval | Check |
|---|---|
| Every shift | Brake action on the first lift; twistlock and landed lights; rope seating by eye; wind reading plausible |
| Weekly | Hoist brake lining thickness and thruster for leaks; spreader hoses and oil level; festoon carriers |
| Monthly | Hoist, trolley and boom ropes along their full length, with attention to the drum crossover zones; rail clamps |
| Six-monthly | Load cell calibration with the test weight; limit switch function tests; slip rings and brushes |

The periodic inspections on the pages before this appendix give the steps for these checks.
Rope discard decisions follow the current rope inspection standard used by the terminal, not this table.
"""

INSPECTIONS = [
    {"title": "Hoist brake inspection", "every": "weekly",
     "steps": ["Watch both brakes open and close on a hoist command without load: full stroke, both together",
               "Measure the lining thickness on both shoes of each brake; plan replacement below 6 mm, replace below 5 mm",
               "Look for oil under each thruster and for blue marks or scoring on the discs",
               "Check the brake-open and wear switches are tight and their cams marked"],
     "prevents": ["lining_worn", "thruster_failed", "brake_switch_misadjusted"]},
    {"title": "Rope inspection: hoist, trolley and boom", "every": "every 250 running hours",
     "steps": ["Run each rope past a fixed point at slow speed and look for broken wires, kinks, flat spots and rust",
               "Measure the rope diameter at the drum crossover zones and at the sheaves used most",
               "Check every rope lies in its groove and the drum turns are tight and even",
               "Check the rope ends, clamps and the trolley rope tensioner position",
               "Record the findings against the discard criteria of the rope standard used by the terminal"],
     "prevents": ["rope_broken_wires", "rope_off_sheave", "trolley_rope_slack", "boom_rope_slack"]},
    {"title": "Spreader service", "every": "weekly",
     "steps": ["Land the spreader on stands and clean the corners",
               "Grease the twistlocks and turn them ten times; check each head with the wear gauge",
               "Check every landing pin moves freely and springs back",
               "Check hoses, cylinders and the oil level; wipe and look again after cycling every function",
               "Check the slide pads and grease the telescope beams",
               "Check the spreader plug, its seal and its latch"],
     "prevents": ["twistlock_jammed", "landing_pin_stuck", "spreader_oil_low", "telescope_binding", "spreader_cable_fault"]},
    {"title": "Air filters: motor blowers, drive cabinets and machinery house", "every": "every 250 running hours",
     "steps": ["Change or clean the hoist motor blower inlet filters",
               "Change the filter mats in the drive cabinet doors and roof outlets",
               "Change the machinery house inlet panels when they are grey over more than half their face",
               "Check every fan runs and air can be felt at each outlet"],
     "prevents": ["blower_airflow_weak", "hoist_drive_cooling_blocked", "mh_filter_blocked"]},
    {"title": "Hoist gearbox oil and condition check", "every": "every 500 running hours",
     "steps": ["Check the oil level in the sight glass with the gearbox at rest and look at its colour",
               "Look for oil at the shaft seals, covers and the drain plug; check the breather is clear",
               "Note the oil temperature after a run of work and compare with the last record",
               "Listen at each bearing housing and measure vibration; compare with the last record",
               "Every 2000 running hours take an oil sample; change the oil every 8000 hours or when the sample says so"],
     "prevents": ["gearbox_oil_low", "gearbox_oil_degraded", "gearbox_bearing_wear", "gearbox_oil_hot"]},
    {"title": "Coupling inspection", "every": "every 1000 running hours",
     "steps": ["With the hoist locked out, remove the guard of each motor coupling and check the elastic element and the play",
               "Read the wear pointer on each drum coupling and record it",
               "Check the paint marks on the motor base bolts are unbroken",
               "Check the trolley drive coupling in the same way",
               "After any motor or gearbox change, measure the alignment before the crane goes back to work"],
     "prevents": ["motor_coupling_worn", "drum_coupling_worn", "coupling_misaligned", "trolley_coupling_worn"]},
    {"title": "Central lubrication check", "every": "weekly",
     "steps": ["Check the reservoir level and refill through the filler nipple before it reaches the lower mark",
               "Start an extra cycle and watch the indicator pin on each distributor move",
               "Walk the grease lines and look for leaks, rubbed pipes and heaps of grease",
               "Check a fresh grease collar shows at the sheave, wheel and drum bearings"],
     "prevents": ["grease_reservoir_empty", "grease_pump_not_cycling", "grease_line_blocked"]},
    {"title": "Trolley brake, wheels, rail and festoon inspection", "every": "monthly",
     "steps": ["Measure the trolley brake friction disc and the air gap",
               "Check the stopping distance from full speed against the mark on the girder",
               "Walk the trolley rail: joints, clips and wear; measure the wheel flanges with the gauge",
               "Check every festoon carrier rolls freely and the loops hang evenly"],
     "prevents": ["trolley_brake_lining_worn", "trolley_wheel_rail", "festoon_snag"]},
    {"title": "Gantry wheels, brakes, rail clamps and storm pins inspection", "every": "monthly",
     "steps": ["Measure the wheel flanges of every bogie with the gauge and look for flat spots",
               "After ten minutes of travel compare the brake and bearing temperatures of all bogies",
               "Set and release the rail clamps and watch the jaws; check the clamp unit oil level",
               "Lower and raise every storm pin, clean the sockets and grease the pins",
               "Check the storm pin and clamp signals follow what is seen"],
     "prevents": ["gantry_wheel_worn", "gantry_brake_dragging", "rail_clamp_not_released", "storm_pin_not_raised",
                  "storm_pin_switch"]},
    {"title": "Limit switch function test", "every": "every three months",
     "steps": ["Run the empty hoist slowly into the upper slowdown and stop limits and measure where it stops",
               "Run the trolley slowly into the slowdown and stop limits at both ends",
               "Raise and lower the boom once and check the up, down and latch signals",
               "Compare the hoist height on the screen with the reference mark on the quay",
               "Check every limit switch lever, striker and bracket is tight and marked with paint"],
     "prevents": ["hoist_limit_stuck", "trolley_limit_struck", "boom_limit_not_made", "boom_latch_switch",
                  "hoist_position_ref_lost"]},
    {"title": "Load cell and overload test", "every": "every six months",
     "steps": ["Hang the empty spreader free and compare the reading with its marked weight",
               "Lift the certified test weight and compare the reading; calibrate if it is more than 1 % out",
               "Check the overload trip acts with the test weight plus the overload margin",
               "Inspect each load cell cable, plug and gland for crushing and water"],
     "prevents": ["load_cell_drift", "load_cell_cable"]},
    {"title": "High-voltage equipment, transformer and slip ring inspection", "every": "yearly",
     "steps": ["Have the authorised person isolate, test dead and earth the supply",
               "Vacuum the transformer and check its connections for heat marks",
               "Check the transformer room fan and its thermostat",
               "Open the slip ring housing, measure the brushes and clean the rings",
               "Check the high-voltage fuses, their holders and the cable terminations for tracking marks",
               "Measure and record the insulation of the trailing cable"],
     "prevents": ["transformer_overheating", "transformer_fan_stopped", "slipring_worn", "hv_phase_missing"]},
    {"title": "Control power and electrical room check", "every": "every three months",
     "steps": ["Run the UPS battery test and read the date on the batteries; replace after four years",
               "Measure each 24 V supply under load and compare the load current with the rating",
               "Clean the air conditioner filter and coil and check the condensate runs away",
               "Read the room temperature record for the hottest week"],
     "prevents": ["ups_battery_end", "control_24v_weak", "eroom_aircon_failed"]},
    {"title": "Fire detection and elevator safety test", "every": "every six months",
     "steps": ["Tell the control room, then test every smoke detector with test smoke",
               "Switch off the fire panel feeder for one minute and confirm it runs on its batteries",
               "Check every elevator landing door lock: the car must not start with a door unlocked",
               "Have the authorised elevator technician make the safety gear drop test",
               "Enter the results in the fire and elevator logs"],
     "prevents": ["smoke_detector_dirty", "fire_panel_supply", "elevator_door_lock", "elevator_safety_tripped"]},
    {"title": "Snag protection and trim, list and skew hydraulics check", "every": "monthly",
     "steps": ["Read the accumulator pressure at the start of a shift and after thirty minutes with the pump off",
               "Check the gas pre-charge of each accumulator every six months",
               "Look for oil at the cylinders, hoses and valve blocks on the backreach",
               "Mark the cylinder rods at mid-stroke and look for movement after ten minutes",
               "Check all snag cylinders show home"],
     "prevents": ["snag_pressure_low", "tls_cylinder_drifting", "snag_cylinder_not_home"]},
    {"title": "Lights and anemometer check", "every": "monthly",
     "steps": ["At dusk count the aviation warning lights from the quay",
               "Switch on the floodlights and note any dark or flickering fitting",
               "Compare the wind reading with the neighbouring crane's and watch the cups turn"],
     "prevents": ["aviation_lamp_failed", "floodlight_failed", "anemometer_frozen"]},
]


def build(data=None):
    """data: a module holding MODEL, MANUAL, VERSION, VARIANT, ASSETS, KEYS, EVIDENCE, FAULTS, INTRO, APPENDIX and,
    optionally, INSPECTIONS."""
    d = data or sys.modules[__name__]
    MODEL, MANUAL, VERSION, KEYS, EVIDENCE, FAULTS = d.MODEL, d.MANUAL, d.VERSION, d.KEYS, d.EVIDENCE, d.FAULTS
    INSPECTIONS = getattr(d, "INSPECTIONS", [])
    labels = {k["key"]: k for k in KEYS}
    seed_path = Path("data/synthetic/seed.json")
    seed = json.loads(seed_path.read_text(encoding="utf-8"))
    labels = {**{k["key"]: k for k in seed["observation_keys"] if k["key"] not in labels}, **labels}
    provided = {key for e in EVIDENCE for key in e[5]} | {key for e in seed["evidence_types"] for key in e["provides"]}
    known = {c["name"]: f"{c['title']} ({code})" for code, _, causes in FAULTS for c in causes}
    assert len(known) == sum(len(causes) for _, _, causes in FAULTS), "cause names must be unique"
    for c in (c for _, _, causes in FAULTS for c in causes):
        assert all(x["cause"] in known and x["cause"] != c["name"] for x in c.get("leads_to", [])), c["name"]
    assert all(n in known for i in INSPECTIONS for n in i["prevents"])
    marks = [int(n) for n in re.findall(r"<!-- page (\d+) -->", d.INTRO)]
    assert marks == list(range(2, len(marks) + 2)), "front matter pages must be numbered 2, 3, ... in order"
    md, page, faults = [d.INTRO], len(marks) + 1, []   # the fault codes start on the page after the front matter
    for e in EVIDENCE:
        md.append(f"- **{e[1]}**: " + "; ".join(labels[k]["label"] for k in e[5]))
    for code, description, causes in FAULTS:
        page += 1
        start = page
        md.append(f"\n<!-- page {page} -->\n## Page {page} — {code} {description}\n")
        md.append("| Possible cause | Part | How often |\n|---|---|---|")
        md += [f"| {c['title']} | {c['component']} | {c['frequency']} |" for c in causes]
        for i, c in enumerate(causes):
            if i and i % 2 == 0:
                page += 1
                md.append(f"\n<!-- page {page} -->\n## Page {page} — {code} {description} (continued)")
            ab = [x for x in c["conditions"] if x["cell"] == "ABNORMAL"]
            assert ab and all(x["key"] in provided for x in c["conditions"]), c["name"]
            confirm = "; ".join(
                f"{labels[x['key']]['label']} {x['op']} "
                + (" or ".join(str(v).replace("_", " ") for v in x["value"]) if isinstance(x["value"], list)
                   else str(x["value"]).replace("_", " "))
                + (" (also seen with other causes)" if x["strength"] == "weak" else "") for x in ab)
            more = ""
            if c.get("parts") or c.get("tools"):
                more += ("\n\n**Parts and tools.** Parts: " + ("; ".join(c.get("parts", [])) or "none needed")
                         + ". Tools: " + ("; ".join(c.get("tools", [])) or "ordinary hand tools") + ".")
            if c.get("minutes"):
                more += f"\n\n**Typical time.** About {c['minutes']} minutes once the crane is safe to work on."
            if c.get("verify"):
                more += "\n\n**After the repair, confirm.**\n\n" + "\n".join(f"- {v}" for v in c["verify"])
            if c.get("leads_to"):
                more += "\n\n**Can lead to.**\n\n" + "\n".join(
                    f"- {known[x['cause']]}: {x['why']}" for x in c["leads_to"])
            md.append(f"\n### {c['title']}\n\n**Typical signs.** {c['signs']}\n\n**Evidence.** {confirm}\n\n"
                      f"**Procedure: {c['procedure']['title']}**\n\nBefore you start: "
                      + ("; ".join(c["procedure"]["preconditions"]) or "no special precondition") + ".\n\n"
                      + "\n".join(f"{n}. {s}" for n, s in enumerate(c["procedure"]["steps"], 1)) + more)
        faults.append({"model": MODEL, "code": code, "description": description, "manual": MANUAL, "page": start,
                       "causes": causes})
    inspections = []
    for i, x in enumerate(INSPECTIONS):
        if i % 3 == 0:
            page += 1
            md.append(f"\n<!-- page {page} -->\n## Page {page} — Periodic inspections" + (" (continued)" if i else ""))
        md.append(f"\n### {x['title']}\n\n**How often.** {x['every'][0].upper()}{x['every'][1:]}.\n\n"
                  + "\n".join(f"{n}. {s}" for n, s in enumerate(x["steps"], 1))
                  + "\n\n**Helps to prevent.** " + "; ".join(known[n] for n in x["prevents"]) + ".")
        inspections.append({"id": f"{MODEL}:{re.sub(r'[^a-z0-9]+', '_', x['title'].lower()).strip('_')}",
                            "model": MODEL, "title": x["title"], "every": x["every"], "steps": x["steps"],
                            "prevents": x["prevents"], "manual": MANUAL, "page": page})
    assert len({i["id"] for i in inspections}) == len(inspections), "inspection titles must be unique"
    md.append(f"\n<!-- page {page + 1} -->\n" + d.APPENDIX)
    faults.append({"model": MODEL, "code": "OTHER", "description": "No fault code, or a symptom not in the manual",
                   "manual": MANUAL, "page": None, "causes": []})
    out = Path("data/synthetic/manuals") / f"{MANUAL}-v{VERSION}.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")

    # replace this model's entries, leave everything else in the seed untouched
    new_keys, new_ev = {k["key"] for k in KEYS}, {e[0] for e in EVIDENCE}
    seed["models"] = [m for m in seed["models"] if m["id"] != MODEL] + [
        {"id": MODEL, "manufacturer": "PortLens Synthetic", "variant": d.VARIANT,
         "firmware_scope": ["1.0"]}]
    seed["assets"] = [a for a in seed["assets"] if a["model"] != MODEL] + [
        {"asset_id": a, "model": MODEL} for a in d.ASSETS]
    seed["observation_keys"] = [k for k in seed["observation_keys"] if k["key"] not in new_keys] + KEYS
    seed["evidence_types"] = [e for e in seed["evidence_types"] if e["id"] not in new_ev] + [
        {"id": i, "name": n, "category": c, "cost": cost, "r": r, "allowed": True, "provides": p}
        for i, n, c, cost, r, p in EVIDENCE]
    seed["manuals"] = [m for m in seed["manuals"] if m["id"] != MANUAL] + [
        {"id": MANUAL, "version": VERSION, "applies_to": [MODEL], "effective_date": "2026-12-08",
         "source": out.as_posix(), "pages": page + 1,
         # the graph records which text it was built from; a changed manual without a rebuilt graph is detectable
         "sha256": hashlib.sha256(out.read_bytes()).hexdigest()}]
    seed["faults"] = [f for f in seed["faults"] if f["model"] != MODEL] + faults
    seed["inspections"] = [i for i in seed.get("inspections", []) if i["model"] != MODEL] + inspections
    seed_path.write_text(json.dumps(seed, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return len(faults) - 1, sum(len(f["causes"]) for f in faults), page + 1


if __name__ == "__main__":
    print("fault codes: %d, causes: %d, pages: %d" % build())
