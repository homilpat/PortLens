"""Builds the synthetic PL-STS40 maintenance manual and its graph seed from one source, so page references match.

Self-authored from general crane engineering knowledge. Not manufacturer data; codes, values and procedures are
fictional. Run from the repository root:  python scripts/build_sts_manual.py
Writes data/synthetic/manuals/SYN-STS40-v1.md and replaces the PL-STS40 entries in data/synthetic/seed.json.
"""
import hashlib
import json
import sys
from pathlib import Path

MODEL, MANUAL, VERSION = "PL-STS40", "SYN-STS40", "1"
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
]

EVIDENCE = [
    ("sts_drive_screen", "Drive status screen in the crane monitoring system", "monitoring_screen", 0.1, 0.7,
     ["hoist_encoder_state", "trolley_encoder_state", "hoist_motor_temp_c", "thermistor_state", "brake_supply"]),
    ("sts_load_screen", "Load and spreader screen in the crane monitoring system", "monitoring_screen", 0.1, 0.7,
     ["hoist_load_t", "load_cell_state", "landed_signal", "twistlock_feedback", "telescope_signal", "spreader_link",
      "spreader_hyd_pressure_bar"]),
    ("sts_safety_screen", "Safety and interlock screen in the crane monitoring system", "monitoring_screen", 0.1, 0.7,
     ["slack_rope_switch", "rail_clamp_state", "gantry_skew_state", "boom_latch_signal", "estop_chain", "wind_speed_ms",
      "network_state", "remote_io_power"]),
    ("sts_brake_walkround", "Hoist brake inspection from the machinery house walkway", "external_visual", 0.4, 0.5,
     ["brake_thruster_state", "brake_lining_mm"]),
    ("sts_rope_walkround", "Rope, sheave and drum inspection", "external_visual", 0.5, 0.5,
     ["rope_condition", "rope_seating", "spreader_level", "boom_rope_state", "trolley_rope_tension"]),
    ("sts_spreader_walkround", "Spreader inspection on the ground", "external_visual", 0.4, 0.5,
     ["twistlock_movement", "spreader_oil_level", "telescope_motion", "valve_coil_state"]),
    ("sts_trolley_walkround", "Trolley, festoon and rail inspection", "external_visual", 0.5, 0.5,
     ["festoon_condition", "trolley_wheel_condition", "motor_blower_state"]),
    ("sts_gantry_walkround", "Gantry, cable reel and quay-level inspection", "external_visual", 0.4, 0.5,
     ["gantry_brake_state", "anticollision_sensor", "cable_reel_tension", "slipring_condition", "cable_guide_state",
      "anemometer_state", "boom_latch_by_eye"]),
]


def cause(name, title, part, freq, abnormal, normal, signs, proc, steps, pre):
    """abnormal: [(key, op, value)] ; normal: [key]."""
    conds = [{"key": k, "cell": "ABNORMAL", "op": op, "value": v, "strength": "strong", "exclusive": False}
             for k, op, v in abnormal] + [{"key": k, "cell": "NORMAL"} for k in normal]
    return {"name": name, "title": title, "frequency": freq, "conditions": conds, "component": part, "signs": signs,
            "procedure": {"title": proc, "steps": steps, "preconditions": pre}}


FAULTS = [
    ("HB01", "Hoist brake fault", [
        cause("thruster_failed", "Hoist brake thruster not lifting", "Hoist brake", "occasional",
              [("brake_thruster_state", "in", ["no_stroke", "leaking", "partial_stroke"])], ["brake_supply", "brake_lining_mm"],
              "The hoist will not start or stops straight after starting; one brake stays closed while the other opens; oil "
              "under the thruster or a hot smell from the brake disc.",
              "Replace the hoist brake thruster",
              ["Confirm the brake holds the load with the spreader landed", "Disconnect and remove the thruster",
               "Fit the replacement and set the stroke to the mark on the brake arm",
               "Test release and closing ten times without load, then with a light container"], [PERMIT, LOTO, GROUND]),
        cause("brake_switch_misadjusted", "Hoist brake limit switch out of adjustment", "Hoist brake", "common",
              [("brake_status", "eq", "mismatch")], ["brake_thruster_state", "brake_supply", "brake_lining_mm"],
              "The brake opens and closes normally by eye, but the fault comes and goes, often after a hard stop or after "
              "the lining was changed.",
              "Adjust the hoist brake limit switch",
              ["Watch the brake open and confirm full stroke by eye", "Reset the switch cam so it changes state at full stroke",
               "Tighten and mark the cam", "Cycle the brake ten times and confirm the signal follows every time"],
              [PERMIT, LOTO, GROUND]),
        cause("lining_worn", "Hoist brake lining worn", "Hoist brake", "occasional",
              [("brake_lining_mm", "lt", 5)], ["brake_supply"],
              "Longer stopping distance when lowering; the load creeps after stopping; brake wear warning; scoring or blue "
              "marks on the disc.",
              "Replace the hoist brake linings",
              ["Measure both linings and the disc", "Replace the linings as a pair", "Bed in with light stops as the brake maker describes",
               "Reset the wear switch and record the new thickness"], [PERMIT, LOTO, GROUND]),
        cause("brake_supply_lost", "Hoist brake supply missing", "Hoist brake", "rare",
              [("brake_supply", "eq", "absent")], ["brake_lining_mm"],
              "Both hoist brakes stay closed; no click from the brake contactor when a hoist command is given; happens "
              "suddenly, not gradually.",
              "Restore the hoist brake supply",
              ["Check the brake supply breaker and fuse", "Check the brake contactor pulls in on command",
               "Replace the failed part", "Test release without load"], [PERMIT, LOTO, GROUND]),
    ]),
    ("HL02", "Hoist overload", [
        cause("overweight_container", "Container heavier than the rated load", "Hoist load path", "common",
              [("hoist_load_t", "gt", 65)], ["load_cell_state"],
              "Trips as the container leaves the ground or the ship; the same container trips every time; other containers "
              "lift normally.",
              "Set the overweight container aside",
              ["Land the container", "Report the measured weight to the control room", "Do not lift it again with this crane mode",
               "Continue with the next container and confirm normal readings"], [GROUND]),
        cause("load_cell_drift", "Load cell reading drifting", "Load cell", "occasional",
              [("load_cell_state", "eq", "drifting")], [],
              "The empty spreader does not read close to its own weight; the reading changes with temperature or after rain; "
              "overload trips on containers known to be light.",
              "Recalibrate the load cells",
              ["Hang the empty spreader free and note each load cell", "Zero and calibrate with the test weight",
               "Replace a cell that will not hold calibration", "Lift a container of known weight to confirm"], [PERMIT, WIND]),
        cause("load_cell_cable", "Load cell cable or connector damaged", "Load cell", "occasional",
              [("load_cell_state", "eq", "no_signal")], [],
              "The load reading drops to nothing or jumps to full scale; worse when the trolley moves; one corner reads "
              "nothing.",
              "Repair the load cell cable",
              ["Find the corner with no signal", "Inspect the cable and plug for crushing and water", "Replace the cable or plug",
               "Check zero and lift a container of known weight"], [PERMIT, LOTO, HEIGHT]),
    ]),
    ("HS03", "Hoist speed feedback fault", [
        cause("hoist_encoder_coupling", "Hoist encoder coupling loose", "Hoist encoder", "occasional",
              [("hoist_encoder_state", "eq", "jumping")], ["hoist_motor_temp_c"],
              "The hoist jerks or hunts at steady speed; trips more often when lowering fast; a ticking sound from the motor "
              "non-drive end.",
              "Re-fit the hoist encoder coupling",
              ["Remove the encoder cover", "Check the coupling and its grub screws", "Replace a worn coupling and tighten to the mark",
               "Run the hoist slowly up and down and confirm a steady speed reading"], [PERMIT, LOTO, GROUND]),
        cause("hoist_encoder_supply", "Hoist encoder cable or supply failed", "Hoist encoder", "rare",
              [("hoist_encoder_state", "eq", "no_signal")], [],
              "The hoist will not move at all and trips at once on a command; started after rain, washing or work in the "
              "machinery house.",
              "Repair the hoist encoder connection",
              ["Check the encoder plug for water and bent pins", "Check the supply at the drive terminal",
               "Replace the cable or the encoder", "Run the hoist slowly and confirm the speed reading"], [PERMIT, LOTO, GROUND]),
    ]),
    ("HM04", "Hoist motor overtemperature", [
        cause("blower_stopped", "Hoist motor blower not running", "Hoist motor", "occasional",
              [("motor_blower_state", "eq", "stopped")], ["thermistor_state"],
              "The motor is hot to stand near; no air from the blower outlet; trips after a run of heavy lifts and clears "
              "after a wait.",
              "Restore the hoist motor blower",
              ["Check the blower breaker and overload", "Check the blower turns freely by hand", "Replace the blower motor if seized",
               "Run the hoist and confirm the winding temperature falls"], [PERMIT, LOTO, GROUND]),
        cause("blower_airflow_weak", "Hoist motor blower filter blocked", "Hoist motor", "common",
              [("motor_blower_state", "eq", "weak_airflow")], ["thermistor_state"],
              "The blower runs but little air comes out; dust or salt crust on the inlet; trips on hot afternoons.",
              "Clean the hoist motor blower filter",
              ["Remove the inlet filter", "Clean or replace it", "Clear the air path of dust",
               "Run the hoist and confirm the winding temperature falls"], [PERMIT, LOTO]),
        cause("thermistor_fault", "Hoist motor thermistor circuit open", "Hoist motor", "rare",
              [("thermistor_state", "in", ["open_circuit", "short_circuit"])], ["motor_blower_state"],
              "The fault appears with a cold motor, even at the start of a shift; the temperature reading is fixed or "
              "impossible.",
              "Repair the hoist motor thermistor circuit",
              ["Measure the thermistor at the motor terminal box", "Check the cable to the drive", "Repair the cable or switch to the spare thermistor",
               "Confirm a plausible temperature reading"], [PERMIT, LOTO, GROUND]),
        cause("hoist_duty_heavy", "Hoist worked beyond its duty cycle", "Hoist motor", "occasional",
              [("hoist_motor_temp_c", "gt", 120)], ["motor_blower_state", "thermistor_state"],
              "A long run of heavy containers without pause; the blower is running and clean; temperature falls normally "
              "when the crane rests.",
              "Let the hoist motor cool and review the work plan",
              ["Park the spreader and let the blower run", "Wait until the winding temperature is back in the normal range",
               "Tell the control room about the heavy sequence", "Resume and watch the temperature"], [GROUND]),
    ]),
    ("RP05", "Hoist rope fault", [
        cause("slack_rope_on_landing", "Rope went slack on landing", "Hoist rope", "common",
              [("slack_rope_switch", "eq", "tripped")], ["rope_condition", "rope_seating"],
              "Happens when landing on a container or the quay; the ropes hang loose for a moment; nothing looks damaged.",
              "Reset after a slack rope trip",
              ["Raise slowly until all four ropes carry load", "Walk the rope path and confirm every rope is in its groove",
               "Reset the trip", "Make one slow lift and landing to confirm"], [WIND]),
        cause("rope_off_sheave", "Rope out of its sheave groove or crossed on the drum", "Hoist rope", "rare",
              [("rope_seating", "in", ["off_groove", "crossed_on_drum"])], [],
              "A scraping or banging sound from the trolley or the drum; the spreader hangs unevenly; often follows a slack "
              "rope event.",
              "Re-seat the hoist rope",
              ["Stop all hoist motion", "Take the load off the rope with the spreader landed", "Guide the rope back into the groove with the proper tools",
               "Inspect the rope where it ran off and discard it if damaged", "Run the full hoist path slowly"],
              [PERMIT, LOTO, GROUND, HEIGHT]),
        cause("rope_broken_wires", "Hoist rope past its discard limit", "Hoist rope", "occasional",
              [("rope_condition", "in", ["broken_wires", "kinked", "corroded"])], [],
              "Broken wires that catch a rag; a kink or flat spot; rust between strands; a rope that has lost diameter near "
              "the drum crossover.",
              "Replace the hoist rope",
              ["Take the crane out of service", "Measure and record the damage against the discard criteria in the rope standard",
               "Replace the rope with the specified construction and length", "Check the rope ends and clamps",
               "Run in the new rope with light loads"], [PERMIT, LOTO, GROUND, HEIGHT]),
        cause("rope_length_uneven", "Hoist ropes unequal in length", "Hoist rope", "occasional",
              [("spreader_level", "eq", "tilted")], ["rope_condition", "rope_seating"],
              "The empty spreader hangs tilted; twistlocks reach one end of the container first; worse after a new rope was "
              "fitted.",
              "Level the spreader by rope adjustment",
              ["Hang the empty spreader free in calm wind", "Measure the height of each corner", "Adjust the rope anchors or trim cylinders",
               "Repeat until the corners are level"], [PERMIT, WIND, HEIGHT]),
    ]),
    ("SP06", "Twistlock fault", [
        cause("landing_pin_stuck", "Landing pin or its sensor stuck", "Spreader landing pin", "common",
              [("landed_signal", "in", ["partial", "none"])], ["spreader_link", "spreader_hyd_pressure_bar"],
              "The spreader sits flat on the container but the locks will not turn; one landed light stays off; dirt, ice or "
              "a bent pin at one corner.",
              "Free the landing pin and reset its sensor",
              ["Find the corner without a landed signal", "Clean the pin and check it moves freely", "Set the sensor gap and tighten it",
               "Land on a container and confirm all four signals"], [PERMIT, LOTO, GROUND]),
        cause("twistlock_sensor_moved", "Twistlock position sensor out of place", "Spreader twistlock", "common",
              [("twistlock_feedback", "eq", "one_differs")], ["twistlock_movement", "spreader_hyd_pressure_bar", "spreader_link"],
              "All four locks turn by eye, but one lock light disagrees; the fault follows knocks on the spreader corner.",
              "Reset the twistlock position sensor",
              ["Find the corner whose signal disagrees", "Check the sensor bracket and target", "Set the gap and lock the bracket",
               "Lock and unlock ten times on a container and confirm the signals"], [PERMIT, LOTO, GROUND]),
        cause("twistlock_jammed", "Twistlock mechanically jammed", "Spreader twistlock", "occasional",
              [("twistlock_movement", "in", ["stiff", "jammed"])], ["spreader_hyd_pressure_bar"],
              "One lock turns slowly or not at all; grinding at one corner; damage or a bent lock after a hard landing.",
              "Replace the jammed twistlock",
              ["Never force or cut a lock under load", "Land the spreader on stands", "Remove the twistlock and its linkage",
               "Fit a replacement of the same hand and grease it", "Lock and unlock ten times and confirm the signals"],
              [PERMIT, LOTO, GROUND]),
        cause("spreader_pressure_low", "Spreader hydraulic pressure low", "Spreader hydraulic unit", "occasional",
              [("spreader_hyd_pressure_bar", "lt", 110)], ["spreader_oil_level", "spreader_link"],
              "All spreader functions are slow, not just the locks; the pump sounds strained or runs all the time; worse when "
              "cold.",
              "Restore spreader hydraulic pressure",
              ["Check the pump runs and its coupling is sound", "Check the relief valve setting against the plate",
               "Replace the pump or reset the relief valve", "Confirm pressure and cycle every spreader function"],
              [PERMIT, LOTO, GROUND]),
        cause("spreader_oil_low", "Spreader hydraulic oil low or leaking", "Spreader hydraulic unit", "occasional",
              [("spreader_oil_level", "eq", "low")], ["spreader_link"],
              "Oil on the container roof or the quay; functions fade during the shift; the pump sounds like it is sucking "
              "air.",
              "Find the leak and refill the spreader hydraulic oil",
              ["Find the leaking hose, fitting or cylinder", "Replace it and clean up the spilled oil",
               "Refill with the specified oil to the mark", "Bleed and cycle every spreader function"], [PERMIT, LOTO, GROUND]),
        cause("spreader_cable_fault", "Spreader cable or connector fault", "Spreader cable", "occasional",
              [("spreader_link", "in", ["intermittent", "lost"])], [],
              "Several spreader signals drop together; the fault comes and goes with trolley travel or hoisting; the "
              "connector is wet or its latch is loose.",
              "Repair the spreader cable connection",
              ["Inspect the spreader plug and socket for water and burnt pins", "Inspect the cable where it enters the basket",
               "Dry, repair or replace the plug or cable", "Confirm all spreader signals with the spreader hanging and landed"],
              [PERMIT, LOTO, GROUND]),
    ]),
    ("ST07", "Spreader telescope fault", [
        cause("telescope_sensor", "Telescope position sensor not seen", "Spreader telescope", "common",
              [("telescope_signal", "in", ["between_positions", "missing"])], ["telescope_motion", "spreader_link"],
              "The beams reach the stop by eye, but the size light does not come on; the crane refuses to lock.",
              "Reset the telescope position sensor",
              ["Extend to the position that is not seen", "Check the sensor and its target plate", "Set the gap and lock the bracket",
               "Change size three times and confirm each position signal"], [PERMIT, LOTO, GROUND]),
        cause("telescope_binding", "Telescope beams binding on worn slide pads", "Spreader telescope", "occasional",
              [("telescope_motion", "in", ["jerky", "stuck"])], ["spreader_hyd_pressure_bar"],
              "The beams move in jerks or one side lags; squealing while telescoping; shiny wear marks on the beams.",
              "Replace the telescope slide pads",
              ["Support the spreader on stands", "Measure the slide pad clearance", "Replace worn pads and shim to the clearance on the plate",
               "Grease and change size three times"], [PERMIT, LOTO, GROUND]),
        cause("spreader_valve_coil", "Spreader valve coil not responding", "Spreader hydraulic unit", "rare",
              [("valve_coil_state", "eq", "no_response")], ["spreader_hyd_pressure_bar", "spreader_link"],
              "One function is dead while the others work; no click at the valve block on command.",
              "Replace the spreader valve coil",
              ["Identify the valve for the dead function", "Check the plug and measure the coil", "Replace the coil or the plug",
               "Operate the function ten times"], [PERMIT, LOTO, GROUND]),
    ]),
    ("TR08", "Trolley travel fault", [
        cause("trolley_rope_slack", "Trolley rope tension lost", "Trolley rope", "occasional",
              [("trolley_rope_tension", "eq", "slack")], ["trolley_encoder_state"],
              "The trolley starts with a jolt or overshoots; the rope sags on the boom; the tensioner is at the end of its "
              "travel.",
              "Re-tension the trolley rope",
              ["Park the trolley at the tensioning position", "Tension to the mark on the tensioner", "Inspect the rope ends and the tensioner cylinder",
               "Travel the full length slowly both ways"], [PERMIT, LOTO, BOOM, HEIGHT]),
        cause("trolley_encoder", "Trolley position signal unstable", "Trolley encoder", "occasional",
              [("trolley_encoder_state", "in", ["jumping", "no_signal"])], ["trolley_rope_tension"],
              "The trolley stops short or over the wrong lane; the position on the screen jumps; slowdown comes too early or "
              "too late.",
              "Repair the trolley position feedback",
              ["Check the encoder wheel or coupling for slip", "Check the cable and plug", "Replace the faulty part",
               "Re-reference the position and travel the full length"], [PERMIT, LOTO, BOOM]),
        cause("festoon_snag", "Festoon cable snagged or damaged", "Festoon", "occasional",
              [("festoon_condition", "in", ["snagged", "damaged"])], [],
              "A carrier is stuck or off its track; loops hang unevenly; trips come at the same trolley position.",
              "Free and repair the festoon",
              ["Stop trolley travel", "Free the stuck carrier and check its wheels", "Replace damaged cable or carriers",
               "Travel the full length slowly and watch the loops"], [PERMIT, LOTO, BOOM, HEIGHT]),
        cause("trolley_wheel_rail", "Trolley wheel flange wear or rail joint step", "Trolley wheels", "rare",
              [("trolley_wheel_condition", "in", ["flange_wear", "rail_joint_step"])], ["trolley_rope_tension"],
              "A bang or a knock at the same place on every pass; metal dust on the rail; the trolley crabs to one side.",
              "Correct the trolley rail joint or replace the wheel",
              ["Mark the place where the knock occurs", "Measure the rail joint step and the wheel flange", "Grind or shim the joint, or replace the wheel",
               "Travel the full length and listen"], [PERMIT, LOTO, BOOM, HEIGHT]),
    ]),
    ("GA09", "Gantry travel fault", [
        cause("gantry_skew", "Gantry legs out of step", "Gantry drive", "occasional",
              [("gantry_skew_state", "eq", "skewed")], ["rail_clamp_state", "gantry_brake_state"],
              "One side arrives before the other; wheel flanges squeal on the rail; trips after a long travel.",
              "Square the gantry and check the drives",
              ["Travel slowly to the squaring marks", "Square the crane with the skew correction mode",
               "Compare motor currents left and right", "Inspect the lagging side's brakes and drives"], [PERMIT, WIND]),
        cause("rail_clamp_not_released", "Rail clamp not released", "Rail clamp", "common",
              [("rail_clamp_state", "in", ["clamped", "mismatch"])], [],
              "The gantry will not start; one clamp is still on the rail by eye; common after high wind or a power dip.",
              "Release and check the rail clamp",
              ["Check the clamp hydraulic unit and its oil", "Release the clamp and watch the jaws clear the rail",
               "Reset the clamp limit switch if the jaws are clear", "Travel a short distance each way"], [PERMIT, WIND]),
        cause("gantry_brake_dragging", "Gantry wheel brake dragging", "Gantry brake", "occasional",
              [("gantry_brake_state", "eq", "dragging")], ["rail_clamp_state"],
              "One bogie is hot or smells; the crane pulls to one side; high current on one gantry drive.",
              "Free the dragging gantry brake",
              ["Find the hot bogie", "Check the brake air gap and release", "Adjust or replace the brake",
               "Travel and compare temperatures after ten minutes"], [PERMIT, LOTO]),
        cause("anticollision_dirty", "Anti-collision sensor dirty or out of line", "Anti-collision sensor", "common",
              [("anticollision_sensor", "in", ["dirty", "misaligned"])], ["rail_clamp_state"],
              "The gantry slows or stops with nothing in the way; worse in rain, fog or low sun; fine after the lens is "
              "wiped.",
              "Clean and align the anti-collision sensor",
              ["Clean the lens with a soft cloth", "Check the bracket for knocks", "Align to the target on the neighbouring crane",
               "Approach the neighbour slowly and confirm the slowdown and stop distances"], [PERMIT]),
    ]),
    ("CR10", "Cable reel fault", [
        cause("reel_tension", "Cable reel tension wrong", "Cable reel", "occasional",
              [("cable_reel_tension", "in", ["slack", "over_tension"])], ["cable_guide_state"],
              "Cable lies loose on the quay or is pulled tight at the guide; the reel lags or races when the gantry changes "
              "direction.",
              "Reset the cable reel tension",
              ["Check the reel drive and its torque setting", "Check the dancer or tension arm moves freely",
               "Set the tension to the mark", "Travel both ways past the feed point and watch the cable"], [PERMIT, LOTO]),
        cause("slipring_worn", "Cable reel slip rings worn", "Cable reel slip ring", "rare",
              [("slipring_condition", "in", ["worn", "arcing_marks"])], [],
              "Brief power or signal drops while the gantry travels; a burnt smell or black dust in the slip ring housing.",
              "Service the cable reel slip rings",
              ["Open the housing only after isolation at the quay feed", "Inspect rings and brushes", "Replace brushes and clean or replace rings",
               "Travel both ways and watch the supply voltage"], [PERMIT, "Quay feeder isolated, earthed and locked out", HEIGHT]),
        cause("cable_guide_jam", "Cable guide jammed", "Cable guide", "occasional",
              [("cable_guide_state", "eq", "jammed")], [],
              "The cable rubs or climbs out of the guide; debris in the cable slot; the guide rollers do not turn.",
              "Free the cable guide",
              ["Stop gantry travel", "Clear the slot and the rollers", "Replace seized rollers",
               "Travel both ways past the feed point"], [PERMIT, LOTO]),
    ]),
    ("WD11", "Wind alarm", [
        cause("high_wind", "Wind above the working limit", "Site conditions", "common",
              [("wind_speed_ms", "gt", 20)], ["anemometer_state"],
              "Gusts can be felt and seen; neighbouring cranes alarm at the same time; the spreader swings without trolley "
              "motion.",
              "Secure the crane for wind",
              ["Land the container and raise the spreader", "Park at the tie-down position", "Set rail clamps, storm pins and tie-downs",
               "Wait for the control room to clear work"], []),
        cause("anemometer_frozen", "Anemometer not turning", "Anemometer", "occasional",
              [("anemometer_state", "eq", "frozen")], [],
              "The wind reading stays the same for minutes; the cups are still while flags are moving; ice, salt or a worn "
              "bearing.",
              "Replace the anemometer",
              ["Compare with the neighbouring crane's reading", "Work under the site rule for a missing wind reading",
               "Replace the anemometer head", "Confirm the reading follows the neighbour's"], [PERMIT, HEIGHT, WIND]),
        cause("anemometer_cable", "Anemometer signal lost", "Anemometer", "rare",
              [("anemometer_state", "eq", "no_signal")], [],
              "The reading shows nothing or a fixed alarm value; started after lightning, rain or work on the boom tip.",
              "Repair the anemometer signal",
              ["Check the junction box for water", "Check the cable along the boom", "Repair the cable or replace the transmitter",
               "Confirm the reading follows the neighbour's"], [PERMIT, HEIGHT, WIND]),
    ]),
    ("BM12", "Boom latch fault", [
        cause("boom_latch_switch", "Boom latch limit switch not made", "Boom latch", "common",
              [("boom_latch_signal", "eq", "mismatch")], ["boom_latch_by_eye", "boom_rope_state"],
              "The latch is fully in by eye but the crane will not allow trolley travel; the fault follows boom raising and "
              "lowering.",
              "Adjust the boom latch limit switch",
              ["Confirm the latch is fully engaged by eye", "Reset the switch so it is made with the latch home",
               "Lock the adjustment", "Raise and lower the boom once and confirm the signal"], [PERMIT, LOTO, HEIGHT]),
        cause("boom_latch_not_home", "Boom latch not fully engaged", "Boom latch", "rare",
              [("boom_latch_by_eye", "eq", "not_engaged")], [],
              "The latch hook has not dropped over the pin; the boom moved in wind; dirt or lack of grease on the latch.",
              "Engage and service the boom latch",
              ["Keep the trolley off the boom", "Raise the boom slightly and lower it onto the latch", "Clean and grease the latch",
               "Confirm full engagement by eye and by signal"], [PERMIT, HEIGHT, WIND]),
        cause("boom_rope_slack", "Boom hoist rope slack", "Boom hoist rope", "occasional",
              [("boom_rope_state", "eq", "slack")], ["boom_latch_by_eye"],
              "Loose turns on the boom hoist drum; the rope hangs in a belly with the boom down.",
              "Take up the boom hoist rope",
              ["With the boom latched, check the drum for loose turns", "Take up the slack under control",
               "Inspect the rope where it lay loose", "Raise and lower the boom once"], [PERMIT, HEIGHT, WIND]),
    ]),
    ("CM13", "Control and safety chain fault", [
        cause("network_connector", "Control network connector loose", "Control network", "common",
              [("network_state", "eq", "intermittent")], ["remote_io_power"],
              "Several unrelated faults appear and clear together; worse when the trolley or boom moves; a station blinks "
              "on the network screen.",
              "Re-seat the control network connector",
              ["Find the station that drops out", "Check its plug, shield clamp and terminator", "Replace a damaged plug or cable",
               "Watch the network screen through a full work cycle"], [PERMIT, LOTO]),
        cause("remote_io_dead", "Remote I/O station without power", "Remote I/O station", "occasional",
              [("remote_io_power", "eq", "off")], [],
              "A whole group of signals is missing at once, for example everything on the trolley; no lights on the station.",
              "Restore the remote I/O station supply",
              ["Check the station breaker and supply unit", "Check for water in the cabinet", "Replace the failed supply unit",
               "Confirm all signals of that station"], [PERMIT, LOTO]),
        cause("estop_open", "Emergency stop pressed or its chain open", "Emergency stop chain", "common",
              [("estop_chain", "eq", "open")], ["remote_io_power"],
              "Nothing moves and control power will not come on; someone pressed a stop button, or a cable was pulled.",
              "Find and reset the open emergency stop",
              ["Ask on the radio who pressed a stop and why", "Find the open point on the safety screen",
               "Remove the reason for the stop before resetting", "Reset and test the button that was used"], []),
    ]),
]

INTRO = f"""# {MODEL} Ship-to-Shore Container Crane — Maintenance and Troubleshooting Manual

Document {MANUAL}, version {VERSION}. **Synthetic.** Written for PortLens from general crane engineering knowledge.
It describes a fictional crane. Fault codes, limits and procedures are invented and must not be used on real
equipment. It is not derived from any manufacturer's manual.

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

<!-- page 3 -->
## Page 3 — How to use this manual

Each fault code has its own section. A section lists the possible causes. For every cause it gives the typical
signs, the reading that confirms it, the safety checks and the steps. Confirm the cause with the reading before
starting the steps. If nothing fits, record what you saw and what you did; the records manager decides whether it
is added to the manual.

<!-- page 4 -->
## Page 4 — Readings and where to take them

"""

APPENDIX = """## Appendix A — Routine checks

| Interval | Check |
|---|---|
| Every shift | Brake action on the first lift; twistlock and landed lights; rope seating by eye; wind reading plausible |
| Weekly | Hoist brake lining thickness and thruster for leaks; spreader hoses and oil level; festoon carriers |
| Monthly | Hoist, trolley and boom ropes along their full length, with attention to the drum crossover zones; rail clamps |
| Six-monthly | Load cell calibration with the test weight; limit switch function tests; slip rings and brushes |

Rope discard decisions follow the current rope inspection standard used by the terminal, not this table.
"""


def build(data=None):
    """data: a module holding MODEL, MANUAL, VERSION, VARIANT, ASSETS, KEYS, EVIDENCE, FAULTS, INTRO, APPENDIX."""
    d = data or sys.modules[__name__]
    MODEL, MANUAL, VERSION, KEYS, EVIDENCE, FAULTS = d.MODEL, d.MANUAL, d.VERSION, d.KEYS, d.EVIDENCE, d.FAULTS
    labels = {k["key"]: k for k in KEYS}
    seed_path = Path("data/synthetic/seed.json")
    seed = json.loads(seed_path.read_text(encoding="utf-8"))
    labels = {**{k["key"]: k for k in seed["observation_keys"] if k["key"] not in labels}, **labels}
    provided = {key for e in EVIDENCE for key in e[5]} | {key for e in seed["evidence_types"] for key in e["provides"]}
    md, page, faults = [d.INTRO], 4, []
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
                   else str(x["value"]).replace("_", " ")) for x in ab)
            md.append(f"\n### {c['title']}\n\n**Typical signs.** {c['signs']}\n\n**Confirmed by.** {confirm}\n\n"
                      f"**Procedure: {c['procedure']['title']}**\n\nBefore you start: "
                      + ("; ".join(c["procedure"]["preconditions"]) or "no special precondition") + ".\n\n"
                      + "\n".join(f"{n}. {s}" for n, s in enumerate(c["procedure"]["steps"], 1)))
        faults.append({"model": MODEL, "code": code, "description": description, "manual": MANUAL, "page": start,
                       "causes": causes})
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
    seed_path.write_text(json.dumps(seed, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return len(faults) - 1, sum(len(f["causes"]) for f in faults), page + 1


if __name__ == "__main__":
    print("fault codes: %d, causes: %d, pages: %d" % build())
