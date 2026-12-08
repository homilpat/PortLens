# PL-STS40 Ship-to-Shore Container Crane — Maintenance and Troubleshooting Manual

Document SYN-STS40, version 3. **Synthetic.** Written for PortLens from general crane engineering knowledge.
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


- **Drive status screen in the crane monitoring system**: Hoist encoder signal; Trolley position signal; Hoist motor winding temperature; Motor thermistor circuit; Hoist brake supply; Hoist motor current for the load carried; Hoist lifts in the last hour against the duty rating
- **Load and spreader screen in the crane monitoring system**: Load under the spreader; Load cell signal; Landed signals on the spreader; Twistlock feedback; Telescope position signal; Spreader cable and connector; Spreader hydraulic pressure
- **Safety and interlock screen in the crane monitoring system**: Slack rope switch; Rail clamps; Gantry skew; Boom latch signal; Emergency stop chain; Wind speed; Control network; Remote I/O station power; Gantry travel permission; Trolley travel onto the boom
- **Hoist brake inspection from the machinery house walkway**: Hoist brake thruster; Hoist brake lining thickness; Hoist brake disc temperature
- **Rope, sheave and drum inspection**: Hoist rope condition; Rope seating on sheaves and drum; Spreader level when hanging free; Boom hoist rope; Trolley rope tension
- **Spreader inspection on the ground**: Twistlock movement by eye; Spreader hydraulic oil level; Telescope movement by eye; Spreader valve coil; Spreader hydraulic pump; Landing pins by eye
- **Trolley, festoon and rail inspection**: Festoon cable and carriers; Trolley wheels and rail; Hoist motor blower
- **Gantry, cable reel and quay-level inspection**: Gantry wheel brakes; Anti-collision sensor; Cable reel tension; Cable reel slip rings; Cable guide; Anemometer; Boom latch by eye
- **Power supply screen in the crane monitoring system**: High-voltage supply; Main transformer temperature; Control system UPS; 24 V control supply voltage; Hoist drive DC bus pre-charge; Hoist braking resistor; Hoist drive DC bus voltage
- **Control system and cabin screen in the crane monitoring system**: Crane PLC; Remote I/O modules; Joystick signal at rest; Operator seat switch; Cabin levelling; Fire detection panel
- **Limits and positions screen in the crane monitoring system**: Hoist end limit switches; Hoist position against the geared limit switch; Trolley end limit switches; Boom up and down limit switches; Boom angle signal; Storm pins; Gantry motors; Snag protection; Snag protection accumulator pressure; Trim, list and skew position signal; Hoist gearbox oil temperature; Central grease pump; Gantry drive current, side against side
- **Machinery house and electrical room inspection from the walkways**: Hoist drive cabinet cooling; Trolley brake; Trolley drive coupling; Boom hoist brake; Hoist gearbox oil level; Hoist gearbox vibration and noise; Hoist gearbox oil in the sight glass; Hoist motor coupling; Hoist drum coupling wear pointer; Hoist motor to gearbox alignment; Machinery house ventilation fan; Machinery house inlet filters; Electrical room air conditioner; Transformer room fan; Grease reservoir; Grease lines and distributors; Machinery house air temperature; Electrical and transformer room air temperature; Fresh grease at the bearing seals; Hoist gearbox magnetic plug at the last oil check
- **Structure, elevator, lighting and backreach inspection**: Aviation warning lights; Boom and trolley floodlights; Elevator landing doors; Elevator safety gear; Elevator trailing cable; Trim, list and skew cylinders; Snag cylinders; Gantry wheels
- **Operator's account and the fault history list**: When the fault or warning comes; What happened before the fault first appeared; How the trouble has developed; Signals dropping out together; Where the trolley stops against the commanded position; How the spreader meets the container

<!-- page 8 -->
## Page 8 — HB01 Hoist brake fault

| Possible cause | Part | How often |
|---|---|---|
| Hoist brake thruster not lifting | Hoist brake | occasional |
| Hoist brake limit switch out of adjustment | Hoist brake | common |
| Hoist brake lining worn | Hoist brake | occasional |
| Hoist brake supply missing | Hoist brake | rare |

### Hoist brake thruster not lifting

**Typical signs.** One brake stays closed while the other opens; oil under the thruster; the hoist trips at once on a command; a hot smell from the brake disc.

**Evidence.** Hoist brake thruster in no stroke or leaking or partial stroke; When the fault or warning comes eq at once on command (also seen with other causes); Hoist brake disc temperature eq hot (also seen with other causes); Hoist motor current for the load carried eq high (also seen with other causes)

**Procedure: Replace the hoist brake thruster**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Confirm the brake holds the load with the spreader landed
2. Disconnect and remove the thruster
3. Fit the replacement and set the stroke to the mark on the brake arm
4. Test release and closing ten times without load, then with a light container

**Parts and tools.** Parts: Brake thruster with the same stroke and thrust as the plate on the brake; Thruster pivot pins and split pins. Tools: Brake spring caging tool; Spanner set; Steel rule.

**Typical time.** About 120 minutes once the crane is safe to work on.

**After the repair, confirm.**

- The thruster reaches full stroke within one second and the shoes clear the disc on both sides
- The brake holds a rated test load for five minutes with no creep

**Can lead to.**

- Hoist brake lining worn (HB01): A brake that only partly opens drags on the disc and wears the lining quickly.

### Hoist brake limit switch out of adjustment

**Typical signs.** The brake opens and closes normally by eye; the fault comes and goes; it began after a repair on that assembly; it often follows a hard stop.

**Evidence.** Brake eq mismatch

**Procedure: Adjust the hoist brake limit switch**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Watch the brake open and confirm full stroke by eye
2. Reset the switch cam so it changes state at full stroke
3. Tighten and mark the cam
4. Cycle the brake ten times and confirm the signal follows every time

**Parts and tools.** Parts: Limit switch with roller lever, only if the old one is damaged. Tools: Feeler gauge; Small spanners; Paint marker.

**Typical time.** About 40 minutes once the crane is safe to work on.

**After the repair, confirm.**

- The brake-open signal follows the brake on ten cycles in a row
- No hoist brake fault in the fault history after one hour of work

<!-- page 9 -->
## Page 9 — HB01 Hoist brake fault (continued)

### Hoist brake lining worn

**Typical signs.** The load runs on and creeps after stopping; it shows mostly when lowering; brake wear warning; scoring or blue marks on the disc.

**Evidence.** Hoist brake lining thickness lt 5; Hoist brake disc temperature eq hot (also seen with other causes); When the fault or warning comes eq when lowering (also seen with other causes); How the trouble has developed eq grew slowly (also seen with other causes)

**Procedure: Replace the hoist brake linings**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Measure both linings and the disc
2. Replace the linings as a pair
3. Bed in with light stops as the brake maker describes
4. Reset the wear switch and record the new thickness

**Parts and tools.** Parts: Brake lining set, one pair per brake; Lining fixing screws. Tools: Vernier caliper; Torque wrench 40–200 Nm; Brake spring caging tool.

**Typical time.** About 180 minutes once the crane is safe to work on.

**After the repair, confirm.**

- New lining thickness recorded and above 5 mm on both shoes
- Air gap about 1 mm and equal on both sides with the brake open
- The brake holds a rated test load for five minutes with no creep

**Can lead to.**

- Hoist brake limit switch out of adjustment (HB01): As the lining wears, the brake stroke grows and the switch cam no longer changes state at full stroke.

### Hoist brake supply missing

**Typical signs.** Both hoist brakes stay closed; no click from the brake when the motion is commanded; the hoist trips at once on a command; it happens suddenly, not gradually.

**Evidence.** Hoist brake supply eq absent; When the fault or warning comes eq at once on command (also seen with other causes); How the trouble has developed eq sudden (also seen with other causes)

**Procedure: Restore the hoist brake supply**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Check the brake supply breaker and fuse
2. Check the brake contactor pulls in on command
3. Replace the failed part
4. Test release without load

**Parts and tools.** Parts: Brake supply fuse; Brake contactor. Tools: Multimeter; Insulated screwdrivers.

**Typical time.** About 60 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Brake supply shows present on the drive screen
- Both hoist brakes open together on a hoist command without load

<!-- page 10 -->
## Page 10 — HL02 Hoist overload

| Possible cause | Part | How often |
|---|---|---|
| Container heavier than the rated load | Hoist load path | common |
| Load cell reading drifting | Load cell | occasional |
| Load cell cable or connector damaged | Load cell | occasional |

### Container heavier than the rated load

**Typical signs.** Trips as the container leaves the ground or the ship; the same container trips every time; other containers lift normally.

**Evidence.** Load under the spreader gt 65; Hoist motor current for the load carried eq high (also seen with other causes)

**Procedure: Set the overweight container aside**

Before you start: Spreader landed and ropes slack.

1. Land the container
2. Report the measured weight to the control room
3. Do not lift it again with this crane mode
4. Continue with the next container and confirm normal readings

**Parts and tools.** Parts: none needed. Tools: Radio to the control room.

**Typical time.** About 15 minutes once the crane is safe to work on.

**After the repair, confirm.**

- The next container lifts with a load reading below 65 t

### Load cell reading drifting

**Typical signs.** The empty spreader does not read close to its own weight; the reading changes with temperature or after rain; overload trips on containers known to be light.

**Evidence.** Load cell signal eq drifting; What happened before the fault first appeared eq rain or washing (also seen with other causes)

**Procedure: Recalibrate the load cells**

Before you start: Work permit issued; Wind below the working limit.

1. Hang the empty spreader free and note each load cell
2. Zero and calibrate with the test weight
3. Replace a cell that will not hold calibration
4. Lift a container of known weight to confirm

**Parts and tools.** Parts: Load cell, only if one will not hold calibration. Tools: Certified test weight; Key for the calibration menu.

**Typical time.** About 120 minutes once the crane is safe to work on.

**After the repair, confirm.**

- The empty spreader reads within 0.5 t of its marked weight
- The test weight reads within 1 % on a lift

<!-- page 11 -->
## Page 11 — HL02 Hoist overload (continued)

### Load cell cable or connector damaged

**Typical signs.** The load reading drops to nothing or jumps to full scale; worse when the trolley moves; one corner reads nothing.

**Evidence.** Load cell signal eq no signal; When the fault or warning comes eq with trolley travel (also seen with other causes)

**Procedure: Repair the load cell cable**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Fall protection worn and anchored.

1. Find the corner with no signal
2. Inspect the cable and plug for crushing and water
3. Replace the cable or plug
4. Check zero and lift a container of known weight

**Parts and tools.** Parts: Load cell cable with moulded plug; Cable glands and ties. Tools: Multimeter; Insulation tester; Side cutters and crimp tool.

**Typical time.** About 90 minutes once the crane is safe to work on.

**After the repair, confirm.**

- All four corners show a steady signal while the trolley travels the full length
- The empty spreader reads within 0.5 t of its marked weight

<!-- page 12 -->
## Page 12 — HS03 Hoist speed feedback fault

| Possible cause | Part | How often |
|---|---|---|
| Hoist encoder coupling loose | Hoist encoder | occasional |
| Hoist encoder cable or supply failed | Hoist encoder | rare |

### Hoist encoder coupling loose

**Typical signs.** The hoist jerks or hunts at steady speed; it shows mostly when lowering; a ticking sound from the motor non-drive end.

**Evidence.** Hoist encoder signal eq jumping; When the fault or warning comes eq when lowering (also seen with other causes)

**Procedure: Re-fit the hoist encoder coupling**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Remove the encoder cover
2. Check the coupling and its grub screws
3. Replace a worn coupling and tighten to the mark
4. Run the hoist slowly up and down and confirm a steady speed reading

**Parts and tools.** Parts: Encoder coupling; Grub screws and thread-locking compound. Tools: Hex key set; Torque screwdriver; Dial gauge with magnetic base.

**Typical time.** About 60 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Speed reading steady at slow and at full speed in both directions
- Encoder shaft run-out below 0.05 mm

**Can lead to.**

- Hoist position out of step with the geared limit switch (LS31): A slipping coupling puts the encoder position out of step with the geared limit switch.

### Hoist encoder cable or supply failed

**Typical signs.** The hoist will not move at all; the hoist trips at once on a command; it started after rain or washing; work in the machinery house can disturb the cable in the same way.

**Evidence.** Hoist encoder signal eq no signal; When the fault or warning comes eq at once on command (also seen with other causes); What happened before the fault first appeared eq rain or washing (also seen with other causes)

**Procedure: Repair the hoist encoder connection**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Check the encoder plug for water and bent pins
2. Check the supply at the drive terminal
3. Replace the cable or the encoder
4. Run the hoist slowly and confirm the speed reading

**Parts and tools.** Parts: Encoder cable with plug; Hoist encoder. Tools: Multimeter; Hex key set.

**Typical time.** About 90 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Encoder supply within 5 % of its rated voltage at the drive terminal
- Speed reading steady at slow speed in both directions

<!-- page 13 -->
## Page 13 — HM04 Hoist motor overtemperature

| Possible cause | Part | How often |
|---|---|---|
| Hoist motor blower not running | Hoist motor | occasional |
| Hoist motor blower filter blocked | Hoist motor | common |
| Hoist motor thermistor circuit open | Hoist motor | rare |
| Hoist worked beyond its duty cycle | Hoist motor | occasional |

### Hoist motor blower not running

**Typical signs.** The blower is still and silent; the motor is hot to stand near; no air moves at the outlet; it trips after a run of heavy lifts and clears after a wait.

**Evidence.** Hoist motor blower eq stopped; Hoist motor winding temperature gt 120 (also seen with other causes); When the fault or warning comes eq after heavy lifts (also seen with other causes)

**Procedure: Restore the hoist motor blower**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Check the blower breaker and overload
2. Check the blower turns freely by hand
3. Replace the blower motor if seized
4. Run the hoist and confirm the winding temperature falls

**Parts and tools.** Parts: Blower motor; Blower overload relay. Tools: Multimeter; Clamp meter; Spanner set.

**Typical time.** About 90 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Strong air flow at the blower outlet
- Blower current within the plate value on all three phases
- Winding temperature falls below 120 C and keeps falling at rest

### Hoist motor blower filter blocked

**Typical signs.** The blower runs but little air comes out; the inlet filter is caked with dust and salt; it comes on hot afternoons.

**Evidence.** Hoist motor blower eq weak airflow; Hoist motor winding temperature gt 120 (also seen with other causes); When the fault or warning comes eq hot afternoons (also seen with other causes)

**Procedure: Clean the hoist motor blower filter**

Before you start: Work permit issued; Crane isolated, locked out and tagged.

1. Remove the inlet filter
2. Clean or replace it
3. Clear the air path of dust
4. Run the hoist and confirm the winding temperature falls

**Parts and tools.** Parts: Blower inlet filter mat. Tools: Vacuum cleaner; Soft brush.

**Typical time.** About 30 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Strong air flow at the blower outlet
- Winding temperature stays below 120 C through twenty lifts

<!-- page 14 -->
## Page 14 — HM04 Hoist motor overtemperature (continued)

### Hoist motor thermistor circuit open

**Typical signs.** The fault appears with a cold motor, even at the start of a shift; the reading on the screen does not move; the temperature shown is impossible for a cold motor.

**Evidence.** Motor thermistor circuit in open circuit or short circuit

**Procedure: Repair the hoist motor thermistor circuit**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Measure the thermistor at the motor terminal box
2. Check the cable to the drive
3. Repair the cable or switch to the spare thermistor
4. Confirm a plausible temperature reading

**Parts and tools.** Parts: Thermistor cable; Terminal block. Tools: Multimeter (never an insulation tester on a thermistor); Insulated screwdrivers.

**Typical time.** About 60 minutes once the crane is safe to work on.

**After the repair, confirm.**

- A cold motor reads close to the machinery house temperature
- The reading rises smoothly during ten lifts

### Hoist worked beyond its duty cycle

**Typical signs.** A long run of heavy containers without pause; the motor is hot to stand near; it trips after a run of heavy lifts and clears after a wait; the blower is running and clean.

**Evidence.** Hoist lifts in the last hour against the duty rating eq above rating; Hoist motor winding temperature gt 120 (also seen with other causes); When the fault or warning comes eq after heavy lifts (also seen with other causes)

**Procedure: Let the hoist motor cool and review the work plan**

Before you start: Spreader landed and ropes slack.

1. Park the spreader and let the blower run
2. Wait until the winding temperature is back in the normal range
3. Tell the control room about the heavy sequence
4. Resume and watch the temperature

**Parts and tools.** Parts: none needed. Tools: Radio to the control room.

**Typical time.** About 30 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Winding temperature back below 100 C before work resumes

<!-- page 15 -->
## Page 15 — RP05 Hoist rope fault

| Possible cause | Part | How often |
|---|---|---|
| Rope went slack on landing | Hoist rope | common |
| Rope out of its sheave groove or crossed on the drum | Hoist rope | rare |
| Hoist rope past its discard limit | Hoist rope | occasional |
| Hoist ropes unequal in length | Hoist rope | occasional |

### Rope went slack on landing

**Typical signs.** Happens when landing on a container or the quay; the ropes hang loose for a moment; nothing looks damaged; it follows a knock or a hard landing.

**Evidence.** Slack rope switch eq tripped; What happened before the fault first appeared eq knock or hard landing (also seen with other causes)

**Procedure: Reset after a slack rope trip**

Before you start: Wind below the working limit.

1. Raise slowly until all four ropes carry load
2. Walk the rope path and confirm every rope is in its groove
3. Reset the trip
4. Make one slow lift and landing to confirm

**Parts and tools.** Parts: none needed. Tools: Hand lamp; Binoculars.

**Typical time.** About 20 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Slack rope switch shows normal
- Every rope lies in its groove on the sheaves and on the drum

**Can lead to.**

- Rope out of its sheave groove or crossed on the drum (RP05): A slack rope can jump out of its sheave groove or cross on the drum.

### Rope out of its sheave groove or crossed on the drum

**Typical signs.** A scraping or banging sound from the trolley or the drum; the empty spreader hangs tilted; it often follows a slack rope event.

**Evidence.** Rope seating on sheaves and drum in off groove or crossed on drum; Spreader level when hanging free eq tilted (also seen with other causes); What happened before the fault first appeared eq knock or hard landing (also seen with other causes)

**Procedure: Re-seat the hoist rope**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack; Fall protection worn and anchored.

1. Stop all hoist motion
2. Take the load off the rope with the spreader landed
3. Guide the rope back into the groove with the proper tools
4. Inspect the rope where it ran off and discard it if damaged
5. Run the full hoist path slowly

**Parts and tools.** Parts: Hoist rope, only if it is damaged where it ran off. Tools: Rope lever bars with soft faces; Rope caliper; Hand lamp.

**Typical time.** About 150 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Rope seated on every sheave and wound in one even layer on the drum
- No broken wires or flat spots where the rope ran off
- Full hoist path run at slow speed without noise

**Can lead to.**

- Hoist rope past its discard limit (RP05): A rope that ran on a sheave rim or under a crossed turn is crushed and breaks wires.

<!-- page 16 -->
## Page 16 — RP05 Hoist rope fault (continued)

### Hoist rope past its discard limit

**Typical signs.** Broken wires that catch a rag; a kink or flat spot; rust between strands; a rope that has lost diameter near the drum crossover.

**Evidence.** Hoist rope condition in broken wires or kinked or corroded

**Procedure: Replace the hoist rope**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack; Fall protection worn and anchored.

1. Take the crane out of service
2. Measure and record the damage against the discard criteria in the rope standard
3. Replace the rope with the specified construction and length
4. Check the rope ends and clamps
5. Run in the new rope with light loads

**Parts and tools.** Parts: Hoist rope of the specified construction and length; Rope clamps or wedge sockets. Tools: Rope caliper; Reeving winch and pilot rope; Torque wrench 40–200 Nm.

**Typical time.** About 480 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Rope end fixings tightened and marked with paint
- At least three turns stay on the drum with the spreader at its lowest point
- The spreader hangs level after the run-in lifts

### Hoist ropes unequal in length

**Typical signs.** The empty spreader hangs tilted; twistlocks reach one end of the container first; it began after rope work.

**Evidence.** How the spreader meets the container eq one end first; Spreader level when hanging free eq tilted (also seen with other causes); What happened before the fault first appeared eq part changed (also seen with other causes)

**Procedure: Level the spreader by rope adjustment**

Before you start: Work permit issued; Wind below the working limit; Fall protection worn and anchored.

1. Hang the empty spreader free in calm wind
2. Measure the height of each corner
3. Adjust the rope anchors or trim cylinders
4. Repeat until the corners are level

**Parts and tools.** Parts: Shim plates for the rope anchors. Tools: Measuring tape or laser distance meter; Spirit level; Spanner set.

**Typical time.** About 120 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Corner heights within 10 mm of each other with the empty spreader hanging free
- All four landed signals come on together on a level container

**Can lead to.**

- Landing pin or its sensor stuck (SP06): A tilted spreader lands one end first and bends or jams the landing pins there.

<!-- page 17 -->
## Page 17 — SP06 Twistlock fault

| Possible cause | Part | How often |
|---|---|---|
| Landing pin or its sensor stuck | Spreader landing pin | common |
| Twistlock position sensor out of place | Spreader twistlock | common |
| Twistlock mechanically jammed | Spreader twistlock | occasional |
| Spreader hydraulic pressure low | Spreader hydraulic unit | occasional |
| Spreader hydraulic oil low or leaking | Spreader hydraulic unit | occasional |
| Spreader cable or connector fault | Spreader cable | occasional |

### Landing pin or its sensor stuck

**Typical signs.** The spreader sits flat on the container but the locks will not turn; one landed light stays off; dirt, ice or a bent pin at one corner.

**Evidence.** Landing pins by eye eq dirty or bent; Landed signals on the spreader in partial or none (also seen with other causes)

**Procedure: Free the landing pin and reset its sensor**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Find the corner without a landed signal
2. Clean the pin and check it moves freely
3. Set the sensor gap and tighten it
4. Land on a container and confirm all four signals

**Parts and tools.** Parts: Landing pin and spring; Proximity sensor. Tools: Feeler gauge; Wire brush; Spanner set.

**Typical time.** About 45 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Sensor gap about 3 mm
- All four landed signals come on and go off together on three landings

### Twistlock position sensor out of place

**Typical signs.** All four locks turn by eye, but one lock light disagrees; it follows a knock or a hard landing.

**Evidence.** Twistlock feedback eq one differs; What happened before the fault first appeared eq knock or hard landing (also seen with other causes)

**Procedure: Reset the twistlock position sensor**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Find the corner whose signal disagrees
2. Check the sensor bracket and target
3. Set the gap and lock the bracket
4. Lock and unlock ten times on a container and confirm the signals

**Parts and tools.** Parts: Proximity sensor; Sensor bracket. Tools: Feeler gauge; Spanner set; Paint marker.

**Typical time.** About 40 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Sensor gap about 3 mm
- Locked and unlocked signals agree on all four corners for ten cycles

<!-- page 18 -->
## Page 18 — SP06 Twistlock fault (continued)

### Twistlock mechanically jammed

**Typical signs.** One lock turns slowly or not at all; grinding at one corner; a bent or damaged lock; it follows a knock or a hard landing.

**Evidence.** Twistlock movement by eye in stiff or jammed

**Procedure: Replace the jammed twistlock**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Never force or cut a lock under load
2. Land the spreader on stands
3. Remove the twistlock and its linkage
4. Fit a replacement of the same hand and grease it
5. Lock and unlock ten times and confirm the signals

**Parts and tools.** Parts: Twistlock assembly of the same hand; Linkage pins and bushes. Tools: Spreader stands; Circlip pliers; Grease gun; Wear gauge for the twistlock head.

**Typical time.** About 120 minutes once the crane is safe to work on.

**After the repair, confirm.**

- All four locks turn fully in under two seconds
- Locked and unlocked signals agree for ten cycles
- The new twistlock head passes the wear gauge

### Spreader hydraulic pressure low

**Typical signs.** All spreader functions are slow, not just the locks; the pump sounds strained and never cuts out; it is worst at the start of a shift.

**Evidence.** Spreader hydraulic pump eq runs all the time; Spreader hydraulic pressure lt 110 (also seen with other causes); When the fault or warning comes eq first thing in shift (also seen with other causes)

**Procedure: Restore spreader hydraulic pressure**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Check the pump runs and its coupling is sound
2. Check the relief valve setting against the plate
3. Replace the pump or reset the relief valve
4. Confirm pressure and cycle every spreader function

**Parts and tools.** Parts: Spreader hydraulic pump; Pump coupling element. Tools: Pressure gauge 0–250 bar with test hose; Hex key set.

**Typical time.** About 120 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Pressure holds at or above 110 bar while a function is operated
- The pump stops when pressure is reached and does not run all the time

<!-- page 19 -->
## Page 19 — SP06 Twistlock fault (continued)

### Spreader hydraulic oil low or leaking

**Typical signs.** Oil on the container roof or the quay; all spreader functions are slow, not just the locks; the trouble grows during the shift; the pump sounds like it is sucking air.

**Evidence.** Spreader hydraulic oil level eq low; Spreader hydraulic pressure lt 110 (also seen with other causes)

**Procedure: Find the leak and refill the spreader hydraulic oil**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Find the leaking hose, fitting or cylinder
2. Replace it and clean up the spilled oil
3. Refill with the specified oil to the mark
4. Bleed and cycle every spreader function

**Parts and tools.** Parts: Hydraulic hose or fitting to match the leaking one; Hydraulic oil of the grade on the tank plate; Cylinder seal kit. Tools: Spanner set; Oil filling pump with filter; Drip tray and absorbent pads.

**Typical time.** About 90 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Oil level at the upper mark with all cylinders retracted
- No fresh oil at the repaired joint after twenty cycles

**Can lead to.**

- Spreader hydraulic pressure low (SP06): With little oil the pump draws air and cannot hold pressure.

### Spreader cable or connector fault

**Typical signs.** Several signals drop out at the same moment; worse when the trolley moves; it started after rain or washing; the connector is wet or its latch is loose.

**Evidence.** Spreader cable and connector in intermittent or lost; Landed signals on the spreader in partial or none (also seen with other causes); When the fault or warning comes eq with trolley travel (also seen with other causes); What happened before the fault first appeared eq rain or washing (also seen with other causes); Signals dropping out together eq group from one place (also seen with other causes)

**Procedure: Repair the spreader cable connection**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Inspect the spreader plug and socket for water and burnt pins
2. Inspect the cable where it enters the basket
3. Dry, repair or replace the plug or cable
4. Confirm all spreader signals with the spreader hanging and landed

**Parts and tools.** Parts: Spreader cable plug and socket; Spreader cable. Tools: Multimeter; Contact cleaner; Hot air blower.

**Typical time.** About 90 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Spreader link shows healthy through a full hoist and trolley cycle
- Plug latch closed and its seal in place

<!-- page 20 -->
## Page 20 — ST07 Spreader telescope fault

| Possible cause | Part | How often |
|---|---|---|
| Telescope position sensor not seen | Spreader telescope | common |
| Telescope beams binding on worn slide pads | Spreader telescope | occasional |
| Spreader valve coil not responding | Spreader hydraulic unit | rare |

### Telescope position sensor not seen

**Typical signs.** The beams reach the stop by eye, but the size light does not come on; the crane refuses to lock.

**Evidence.** Telescope position signal in between positions or missing

**Procedure: Reset the telescope position sensor**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Extend to the position that is not seen
2. Check the sensor and its target plate
3. Set the gap and lock the bracket
4. Change size three times and confirm each position signal

**Parts and tools.** Parts: Proximity sensor; Target plate. Tools: Feeler gauge; Spanner set.

**Typical time.** About 40 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Sensor gap about 3 mm
- Each size position is signalled on three size changes

### Telescope beams binding on worn slide pads

**Typical signs.** The beams move in jerks or one side lags; squealing while telescoping; shiny wear marks on the beams; it has grown worse slowly over weeks.

**Evidence.** Telescope movement by eye in jerky or stuck; How the trouble has developed eq grew slowly (also seen with other causes)

**Procedure: Replace the telescope slide pads**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Support the spreader on stands
2. Measure the slide pad clearance
3. Replace worn pads and shim to the clearance on the plate
4. Grease and change size three times

**Parts and tools.** Parts: Slide pad set; Shim set. Tools: Feeler gauge; Spreader stands; Grease gun.

**Typical time.** About 240 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Slide pad clearance between 1 and 2 mm at every pad
- Both beams move together without jerks over the full stroke

**Can lead to.**

- Telescope position sensor not seen (ST07): Beams that stop short of the end stop are not seen by the position sensor.

<!-- page 21 -->
## Page 21 — ST07 Spreader telescope fault (continued)

### Spreader valve coil not responding

**Typical signs.** One function is dead while the others work; no click at the valve block on command.

**Evidence.** Spreader valve coil eq no response

**Procedure: Replace the spreader valve coil**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Identify the valve for the dead function
2. Check the plug and measure the coil
3. Replace the coil or the plug
4. Operate the function ten times

**Parts and tools.** Parts: Valve coil; Valve plug with indicator lamp. Tools: Multimeter; Small spanners.

**Typical time.** About 30 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Coil resistance matches the value on its label
- The function works on ten commands in a row

<!-- page 22 -->
## Page 22 — TR08 Trolley travel fault

| Possible cause | Part | How often |
|---|---|---|
| Trolley rope tension lost | Trolley rope | occasional |
| Trolley position signal unstable | Trolley encoder | occasional |
| Festoon cable snagged or damaged | Festoon | occasional |
| Trolley wheel flange wear or rail joint step | Trolley wheels | rare |

### Trolley rope tension lost

**Typical signs.** The trolley starts with a jolt; the trolley runs on past its stopping point; the rope sags on the boom and the tensioner is at the end of its travel; it has grown worse slowly over weeks.

**Evidence.** Trolley rope tension eq slack; Where the trolley stops against the commanded position eq overshoots (also seen with other causes); How the trouble has developed eq grew slowly (also seen with other causes)

**Procedure: Re-tension the trolley rope**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Boom down and latched, trolley parked; Fall protection worn and anchored.

1. Park the trolley at the tensioning position
2. Tension to the mark on the tensioner
3. Inspect the rope ends and the tensioner cylinder
4. Travel the full length slowly both ways

**Parts and tools.** Parts: Tensioner cylinder seal kit, if the cylinder leaks. Tools: Rope tension gauge; Spanner set.

**Typical time.** About 120 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Tensioner at its mid-stroke mark
- The trolley starts and stops without a jolt over the full length

### Trolley position signal unstable

**Typical signs.** The trolley stops short or over the wrong lane; the figure on the screen jumps while the motion itself is smooth; slowdown comes in the wrong place.

**Evidence.** Trolley position signal in jumping or no signal; Where the trolley stops against the commanded position eq wrong place

**Procedure: Repair the trolley position feedback**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Boom down and latched, trolley parked.

1. Check the encoder wheel or coupling for slip
2. Check the cable and plug
3. Replace the faulty part
4. Re-reference the position and travel the full length

**Parts and tools.** Parts: Trolley encoder; Encoder wheel or coupling; Encoder cable. Tools: Multimeter; Hex key set.

**Typical time.** About 90 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Trolley position within 20 mm of the parking mark
- Slowdown starts at the same place on three passes

<!-- page 23 -->
## Page 23 — TR08 Trolley travel fault (continued)

### Festoon cable snagged or damaged

**Typical signs.** A carrier is stuck or off its track; loops hang unevenly; it happens at the same place every time.

**Evidence.** Festoon cable and carriers in snagged or damaged; When the fault or warning comes eq at same place (also seen with other causes); What happened before the fault first appeared eq strong wind (also seen with other causes)

**Procedure: Free and repair the festoon**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Boom down and latched, trolley parked; Fall protection worn and anchored.

1. Stop trolley travel
2. Free the stuck carrier and check its wheels
3. Replace damaged cable or carriers
4. Travel the full length slowly and watch the loops

**Parts and tools.** Parts: Festoon carrier; Festoon cable clamp; Festoon cable. Tools: Spanner set; Insulation tester.

**Typical time.** About 120 minutes once the crane is safe to work on.

**After the repair, confirm.**

- All carriers roll freely and the loops hang evenly
- No trip over three full trolley passes

**Can lead to.**

- Control network connector loose (CM13): A snagged festoon pulls on the network cable and loosens its plugs at the trolley.

### Trolley wheel flange wear or rail joint step

**Typical signs.** A bang or a knock under the trolley; it happens at the same place every time; metal dust on the rail; the trolley crabs to one side.

**Evidence.** Trolley wheels and rail in flange wear or rail joint step; When the fault or warning comes eq at same place (also seen with other causes)

**Procedure: Correct the trolley rail joint or replace the wheel**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Boom down and latched, trolley parked; Fall protection worn and anchored.

1. Mark the place where the knock occurs
2. Measure the rail joint step and the wheel flange
3. Grind or shim the joint, or replace the wheel
4. Travel the full length and listen

**Parts and tools.** Parts: Trolley wheel with bearings; Rail joint shims. Tools: Straightedge and feeler gauge; Flange wear gauge; Angle grinder; Hydraulic jack.

**Typical time.** About 360 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Rail joint step below 0.5 mm
- Wheel flange thickness above the wear gauge limit
- No knock on three full passes

**Can lead to.**

- Trolley position signal unstable (TR08): Knocks at the rail joint shake the encoder wheel and its coupling loose.

<!-- page 24 -->
## Page 24 — GA09 Gantry travel fault

| Possible cause | Part | How often |
|---|---|---|
| Gantry legs out of step | Gantry drive | occasional |
| Rail clamp not released | Rail clamp | common |
| Gantry wheel brake dragging | Gantry brake | occasional |
| Anti-collision sensor dirty or out of line | Anti-collision sensor | common |

### Gantry legs out of step

**Typical signs.** One side arrives before the other; wheel flanges squeal on the rail; trips after a long travel; high current on one gantry drive.

**Evidence.** Gantry skew eq skewed; Gantry drive current, side against side eq one side high (also seen with other causes)

**Procedure: Square the gantry and check the drives**

Before you start: Work permit issued; Wind below the working limit.

1. Travel slowly to the squaring marks
2. Square the crane with the skew correction mode
3. Compare motor currents left and right
4. Inspect the lagging side's brakes and drives

**Parts and tools.** Parts: none needed. Tools: Clamp meter; Measuring tape.

**Typical time.** About 60 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Skew shows aligned at the squaring marks
- Motor currents on the two sides within 10 % of each other

### Rail clamp not released

**Typical signs.** The gantry will not start; one clamp is still on the rail by eye; it follows strong wind; a power dip can also leave a clamp on.

**Evidence.** Rail clamps in clamped or mismatch; Gantry travel permission eq refused (also seen with other causes)

**Procedure: Release and check the rail clamp**

Before you start: Work permit issued; Wind below the working limit.

1. Check the clamp hydraulic unit and its oil
2. Release the clamp and watch the jaws clear the rail
3. Reset the clamp limit switch if the jaws are clear
4. Travel a short distance each way

**Parts and tools.** Parts: Clamp limit switch; Hydraulic oil for the clamp unit. Tools: Pressure gauge 0–250 bar with test hose; Feeler gauge.

**Typical time.** About 60 minutes once the crane is safe to work on.

**After the repair, confirm.**

- All clamps show released and the jaws clear the rail by at least 5 mm
- The clamps set again when travel stops

**Can lead to.**

- One gantry motor not driving (GD17): Driving against a clamped rail overloads the gantry motors on that side.

<!-- page 25 -->
## Page 25 — GA09 Gantry travel fault (continued)

### Gantry wheel brake dragging

**Typical signs.** One bogie is hot or smells; the crane pulls to one side; high current on one gantry drive.

**Evidence.** Gantry wheel brakes eq dragging; Gantry drive current, side against side eq one side high (also seen with other causes)

**Procedure: Free the dragging gantry brake**

Before you start: Work permit issued; Crane isolated, locked out and tagged.

1. Find the hot bogie
2. Check the brake air gap and release
3. Adjust or replace the brake
4. Travel and compare temperatures after ten minutes

**Parts and tools.** Parts: Gantry brake friction disc; Brake rectifier. Tools: Feeler gauge; Infrared thermometer; Multimeter.

**Typical time.** About 90 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Brake air gap about 0.4 mm
- After ten minutes of travel all bogies are within 15 C of each other

**Can lead to.**

- Gantry legs out of step (GA09): A dragging brake holds one leg back.

### Anti-collision sensor dirty or out of line

**Typical signs.** The gantry slows or stops with nothing in the way; worse in rain, fog or low sun; fine after the lens is wiped.

**Evidence.** Anti-collision sensor in dirty or misaligned

**Procedure: Clean and align the anti-collision sensor**

Before you start: Work permit issued.

1. Clean the lens with a soft cloth
2. Check the bracket for knocks
3. Align to the target on the neighbouring crane
4. Approach the neighbour slowly and confirm the slowdown and stop distances

**Parts and tools.** Parts: Sensor bracket. Tools: Soft cloth and lens cleaner; Spanner set; Measuring tape.

**Typical time.** About 30 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Slowdown at about 10 m and stop at about 3 m from the neighbouring crane

<!-- page 26 -->
## Page 26 — CR10 Cable reel fault

| Possible cause | Part | How often |
|---|---|---|
| Cable reel tension wrong | Cable reel | occasional |
| Cable reel slip rings worn | Cable reel slip ring | rare |
| Cable guide jammed | Cable guide | occasional |

### Cable reel tension wrong

**Typical signs.** Cable lies loose on the quay or is pulled tight at the guide; the reel lags or races when the gantry changes direction.

**Evidence.** Cable reel tension in slack or over tension

**Procedure: Reset the cable reel tension**

Before you start: Work permit issued; Crane isolated, locked out and tagged.

1. Check the reel drive and its torque setting
2. Check the dancer or tension arm moves freely
3. Set the tension to the mark
4. Travel both ways past the feed point and watch the cable

**Parts and tools.** Parts: Tension arm spring or damper. Tools: Spring balance; Spanner set.

**Typical time.** About 90 minutes once the crane is safe to work on.

**After the repair, confirm.**

- The cable neither lies loose nor lifts off the quay at the feed point
- The reel follows both travel directions without lag

### Cable reel slip rings worn

**Typical signs.** Several signals drop out at the same moment; it happens only while the gantry travels; a burnt smell or black dust in the slip ring housing.

**Evidence.** Cable reel slip rings in worn or arcing marks; When the fault or warning comes eq with gantry travel; Signals dropping out together eq several unrelated (also seen with other causes)

**Procedure: Service the cable reel slip rings**

Before you start: Work permit issued; Quay feeder isolated, earthed and locked out; Fall protection worn and anchored.

1. Open the housing only after isolation at the quay feed
2. Inspect rings and brushes
3. Replace brushes and clean or replace rings
4. Travel both ways and watch the supply voltage

**Parts and tools.** Parts: Brush set; Brush holder springs. Tools: High-voltage tester and earthing set; Vacuum cleaner; Steel rule.

**Typical time.** About 240 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Brush length above half of new
- Supply voltage steady over a full gantry travel

**Can lead to.**

- One high-voltage phase missing (HV18): A burnt ring or a brush that no longer touches stops carrying one phase.

<!-- page 27 -->
## Page 27 — CR10 Cable reel fault (continued)

### Cable guide jammed

**Typical signs.** The cable rubs or climbs out of the guide; debris in the cable slot; the guide rollers do not turn.

**Evidence.** Cable guide eq jammed

**Procedure: Free the cable guide**

Before you start: Work permit issued; Crane isolated, locked out and tagged.

1. Stop gantry travel
2. Clear the slot and the rollers
3. Replace seized rollers
4. Travel both ways past the feed point

**Parts and tools.** Parts: Guide roller. Tools: Spanner set; Scraper.

**Typical time.** About 45 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Every guide roller turns by hand
- The cable runs centred in the guide in both directions

**Can lead to.**

- Cable reel tension wrong (CR10): A jammed guide holds the cable back and the reel pulls it tight.

<!-- page 28 -->
## Page 28 — WD11 Wind alarm

| Possible cause | Part | How often |
|---|---|---|
| Wind above the working limit | Site conditions | common |
| Anemometer not turning | Anemometer | occasional |
| Anemometer signal lost | Anemometer | rare |

### Wind above the working limit

**Typical signs.** Gusts can be felt and seen; neighbouring cranes alarm at the same time; the spreader swings without trolley motion.

**Evidence.** Wind speed gt 20

**Procedure: Secure the crane for wind**

Before you start: no special precondition.

1. Land the container and raise the spreader
2. Park at the tie-down position
3. Set rail clamps, storm pins and tie-downs
4. Wait for the control room to clear work

**Parts and tools.** Parts: none needed. Tools: Radio to the control room.

**Typical time.** About 30 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Rail clamps, storm pins and tie-downs all show set

**Can lead to.**

- Boom latch not fully engaged (BM12): Gusts can move the boom on its latch so the hook no longer sits fully over the pin.
- Rail clamp not released (GA09): Clamps set hard for a storm do not always all release afterwards.

### Anemometer not turning

**Typical signs.** The reading on the screen does not move; the cups are still while flags are moving; ice, salt or a worn bearing.

**Evidence.** Anemometer eq frozen

**Procedure: Replace the anemometer**

Before you start: Work permit issued; Fall protection worn and anchored; Wind below the working limit.

1. Compare with the neighbouring crane's reading
2. Work under the site rule for a missing wind reading
3. Replace the anemometer head
4. Confirm the reading follows the neighbour's

**Parts and tools.** Parts: Anemometer head. Tools: Spanner set; Tool lanyards.

**Typical time.** About 60 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Reading within 2 m/s of the neighbouring crane

<!-- page 29 -->
## Page 29 — WD11 Wind alarm (continued)

### Anemometer signal lost

**Typical signs.** The reading on the screen does not move; it shows nothing or a fixed alarm value; it started after other work was done nearby.

**Evidence.** Anemometer eq no signal; What happened before the fault first appeared eq other work nearby (also seen with other causes)

**Procedure: Repair the anemometer signal**

Before you start: Work permit issued; Fall protection worn and anchored; Wind below the working limit.

1. Check the junction box for water
2. Check the cable along the boom
3. Repair the cable or replace the transmitter
4. Confirm the reading follows the neighbour's

**Parts and tools.** Parts: Anemometer cable; Signal transmitter. Tools: Multimeter; Tool lanyards.

**Typical time.** About 120 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Reading within 2 m/s of the neighbouring crane
- Junction box dry and sealed

<!-- page 30 -->
## Page 30 — BM12 Boom latch fault

| Possible cause | Part | How often |
|---|---|---|
| Boom latch limit switch not made | Boom latch | common |
| Boom latch not fully engaged | Boom latch | rare |
| Boom hoist rope slack | Boom hoist rope | occasional |

### Boom latch limit switch not made

**Typical signs.** The latch is fully in by eye; trolley travel onto the boom is refused; the fault comes and goes; it follows boom raising and lowering.

**Evidence.** Boom latch signal eq mismatch; Trolley travel onto the boom eq refused (also seen with other causes)

**Procedure: Adjust the boom latch limit switch**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Fall protection worn and anchored.

1. Confirm the latch is fully engaged by eye
2. Reset the switch so it is made with the latch home
3. Lock the adjustment
4. Raise and lower the boom once and confirm the signal

**Parts and tools.** Parts: Limit switch with roller lever. Tools: Spanner set; Paint marker.

**Typical time.** About 45 minutes once the crane is safe to work on.

**After the repair, confirm.**

- The latch signal shows latched with the hook home and unlatched when it is lifted

### Boom latch not fully engaged

**Typical signs.** The latch hook has not dropped over the pin; trolley travel onto the boom is refused; it follows strong wind; dirt or lack of grease on the latch.

**Evidence.** Boom latch by eye eq not engaged; Trolley travel onto the boom eq refused (also seen with other causes); What happened before the fault first appeared eq strong wind (also seen with other causes)

**Procedure: Engage and service the boom latch**

Before you start: Work permit issued; Fall protection worn and anchored; Wind below the working limit.

1. Keep the trolley off the boom
2. Raise the boom slightly and lower it onto the latch
3. Clean and grease the latch
4. Confirm full engagement by eye and by signal

**Parts and tools.** Parts: Latch grease. Tools: Grease gun; Wire brush.

**Typical time.** About 60 minutes once the crane is safe to work on.

**After the repair, confirm.**

- The hook sits fully over the pin by eye on both sides
- The latch signal shows latched

<!-- page 31 -->
## Page 31 — BM12 Boom latch fault (continued)

### Boom hoist rope slack

**Typical signs.** Loose turns on the boom hoist drum; the rope hangs in a belly with the boom down.

**Evidence.** Boom hoist rope eq slack

**Procedure: Take up the boom hoist rope**

Before you start: Work permit issued; Fall protection worn and anchored; Wind below the working limit.

1. With the boom latched, check the drum for loose turns
2. Take up the slack under control
3. Inspect the rope where it lay loose
4. Raise and lower the boom once

**Parts and tools.** Parts: none needed. Tools: Rope caliper; Hand lamp.

**Typical time.** About 90 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Rope wound in tight turns on the drum
- Boom raised and lowered once without loose turns forming

<!-- page 32 -->
## Page 32 — CM13 Control and safety chain fault

| Possible cause | Part | How often |
|---|---|---|
| Control network connector loose | Control network | common |
| Remote I/O station without power | Remote I/O station | occasional |
| Emergency stop pressed or its chain open | Emergency stop chain | common |

### Control network connector loose

**Typical signs.** Several unrelated faults appear and clear together; several signals drop out at the same moment; worse when the trolley moves; a station blinks on the network screen.

**Evidence.** Control network eq intermittent; Signals dropping out together eq several unrelated (also seen with other causes)

**Procedure: Re-seat the control network connector**

Before you start: Work permit issued; Crane isolated, locked out and tagged.

1. Find the station that drops out
2. Check its plug, shield clamp and terminator
3. Replace a damaged plug or cable
4. Watch the network screen through a full work cycle

**Parts and tools.** Parts: Network plug; Network cable; Terminating resistor. Tools: Network cable tester; Small screwdrivers.

**Typical time.** About 60 minutes once the crane is safe to work on.

**After the repair, confirm.**

- No station drops out on the network screen through a full work cycle

### Remote I/O station without power

**Typical signs.** A whole group of signals is missing at once, for example everything on the trolley; no lights on the station.

**Evidence.** Remote I/O station power eq off; Signals dropping out together eq group from one place (also seen with other causes); How the trouble has developed eq sudden (also seen with other causes)

**Procedure: Restore the remote I/O station supply**

Before you start: Work permit issued; Crane isolated, locked out and tagged.

1. Check the station breaker and supply unit
2. Check for water in the cabinet
3. Replace the failed supply unit
4. Confirm all signals of that station

**Parts and tools.** Parts: 24 V supply unit for the station. Tools: Multimeter.

**Typical time.** About 45 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Station supply between 23 and 25 V
- All signals of the station are back

<!-- page 33 -->
## Page 33 — CM13 Control and safety chain fault (continued)

### Emergency stop pressed or its chain open

**Typical signs.** Nothing moves and control power will not come on; someone pressed a stop button, or a cable was pulled.

**Evidence.** Emergency stop chain eq open

**Procedure: Find and reset the open emergency stop**

Before you start: no special precondition.

1. Ask on the radio who pressed a stop and why
2. Find the open point on the safety screen
3. Remove the reason for the stop before resetting
4. Reset and test the button that was used

**Parts and tools.** Parts: none needed. Tools: Radio.

**Typical time.** About 15 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Emergency stop chain shows closed
- The button that was used stops the crane again when tested

<!-- page 34 -->
## Page 34 — HD14 Main hoist drive fault

| Possible cause | Part | How often |
|---|---|---|
| Hoist drive cabinet fan stopped or filter blocked | Hoist drive | common |
| Hoist braking resistor open circuit | Hoist braking resistor | rare |
| Hoist drive pre-charge not completing | Hoist drive | rare |

### Hoist drive cabinet fan stopped or filter blocked

**Typical signs.** It trips after a run of heavy lifts and clears after a wait; the cabinet door is warm; the filter mat is grey with dust or no fan can be heard.

**Evidence.** Hoist drive cabinet cooling in fan stopped or filter blocked; When the fault or warning comes eq after heavy lifts (also seen with other causes)

**Procedure: Restore the hoist drive cabinet cooling**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Switch the drive off and wait the discharge time on the cabinet label
2. Replace the filter mats in the door and the roof outlet
3. Spin each fan by hand and replace one that is stiff or noisy
4. Vacuum dust from the heat sink fins without touching the boards
5. Run the hoist and watch the drive temperature

**Parts and tools.** Parts: Cabinet filter mats; Cabinet fan, same size and voltage. Tools: Vacuum cleaner with a plastic nozzle; Insulated screwdrivers; Multimeter.

**Typical time.** About 60 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Air can be felt at the roof outlet with the door closed
- Drive heat sink temperature stays below 70 C through twenty lifts

### Hoist braking resistor open circuit

**Typical signs.** The drive trips on high DC bus voltage with a heavy container, never while lifting; it shows mostly when lowering; a burnt smell or discoloured elements at the resistor bank on the machinery house roof.

**Evidence.** Hoist braking resistor in open circuit or overheated; Hoist drive DC bus voltage eq high; When the fault or warning comes eq when lowering (also seen with other causes)

**Procedure: Replace the damaged braking resistor elements**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack; Fall protection worn and anchored.

1. Switch the drive off and wait the discharge time on the cabinet label
2. Prove the DC bus dead at the test points
3. Measure each resistor element and compare with the value on its plate
4. Replace open or discoloured elements and burnt links
5. Tighten the connections to 20 Nm and refit the guards
6. Lower a heavy container at full speed and watch the DC bus voltage

**Parts and tools.** Parts: Braking resistor element; Stainless connection links and bolts. Tools: Multimeter; Voltage tester rated for the DC bus; Torque wrench 5–25 Nm.

**Typical time.** About 150 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Resistance of the whole bank within 10 % of the plate value
- DC bus voltage stays below its trip level while a heavy container is lowered at full speed

<!-- page 35 -->
## Page 35 — HD14 Main hoist drive fault (continued)

### Hoist drive pre-charge not completing

**Typical signs.** The drive will not become ready after control power is switched on; the main contactor never pulls in; it began after a supply dip or an outage; a long shutdown can do the same.

**Evidence.** Hoist drive DC bus pre-charge eq times out; Hoist drive DC bus voltage eq low (also seen with other causes); What happened before the fault first appeared eq supply dip or outage (also seen with other causes)

**Procedure: Repair the hoist drive pre-charge circuit**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Switch the drive off and wait the discharge time on the cabinet label
2. Check the pre-charge fuses and resistors
3. Check the pre-charge contactor moves freely and its auxiliary contact changes over
4. Replace the failed part
5. Switch on three times and time the pre-charge

**Parts and tools.** Parts: Pre-charge resistor; Pre-charge fuse; Pre-charge contactor. Tools: Multimeter; Voltage tester rated for the DC bus; Insulated screwdrivers.

**Typical time.** About 120 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Pre-charge completes within 5 seconds on three starts in a row
- The main contactor pulls in with one clean click

<!-- page 36 -->
## Page 36 — TD15 Trolley drive and brake fault

| Possible cause | Part | How often |
|---|---|---|
| Trolley brake not releasing | Trolley brake | occasional |
| Trolley brake lining worn | Trolley brake | occasional |
| Trolley drive coupling worn | Trolley drive | occasional |

### Trolley brake not releasing

**Typical signs.** The motor hums and trips on overload without moving; no click from the brake when the motion is commanded; a hot smell from the brake disc; the trolley can be forced to crawl a short way.

**Evidence.** Trolley brake eq not releasing; When the fault or warning comes eq at once on command (also seen with other causes)

**Procedure: Restore the trolley brake release**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Boom down and latched, trolley parked.

1. Measure the coil and the rectifier output with the brake commanded open
2. Replace the rectifier or the coil that has failed
3. Set the air gap to 0.4 mm with the feeler gauge
4. Travel the full length slowly both ways

**Parts and tools.** Parts: Brake rectifier; Brake coil. Tools: Multimeter; Feeler gauge; Spanner set.

**Typical time.** About 90 minutes once the crane is safe to work on.

**After the repair, confirm.**

- The brake clicks open on every travel command
- Air gap between 0.3 and 0.5 mm all round
- Brake housing no more than warm after ten full passes

**Can lead to.**

- Trolley brake lining worn (TD15): Driving through a closed brake burns the lining away.

### Trolley brake lining worn

**Typical signs.** The trolley runs on past its stopping point; the container swings more at the end of travel; the wear mark on the brake is reached; it has grown worse slowly over weeks.

**Evidence.** Trolley brake eq lining worn; Where the trolley stops against the commanded position eq overshoots (also seen with other causes); How the trouble has developed eq grew slowly (also seen with other causes)

**Procedure: Replace the trolley brake friction disc**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Boom down and latched, trolley parked.

1. Park the trolley and chock its wheels
2. Remove the brake cover and measure the friction disc
3. Replace the disc if it is thinner than 8 mm
4. Set the air gap to 0.4 mm
5. Make ten stops from full speed and compare the stopping distance with the mark on the girder

**Parts and tools.** Parts: Trolley brake friction disc; Brake cover seal. Tools: Vernier caliper; Feeler gauge; Wheel chocks; Torque wrench 5–25 Nm.

**Typical time.** About 120 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Friction disc thickness recorded and above 8 mm
- Stopping distance from full speed within the mark on the girder

**Can lead to.**

- Trolley end limit switch struck out of place (LS31): With a longer stopping distance the trolley overruns and strikes the end limit switch.

<!-- page 37 -->
## Page 37 — TD15 Trolley drive and brake fault (continued)

### Trolley drive coupling worn

**Typical signs.** A clunk each time the motion starts or reverses; rubber crumbs under the coupling guard; the trolley shudders at low speed.

**Evidence.** Trolley drive coupling in backlash or element broken

**Procedure: Replace the trolley drive coupling element**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Boom down and latched, trolley parked.

1. Remove the coupling guard
2. Mark both halves and check the play by hand
3. Replace the elastic element and any hub with worn claws
4. Check the alignment with a straightedge on four sides
5. Refit the guard and travel both ways

**Parts and tools.** Parts: Coupling elastic element; Coupling hub. Tools: Straightedge and feeler gauge; Hex key set; Puller.

**Typical time.** About 120 minutes once the crane is safe to work on.

**After the repair, confirm.**

- No play by hand between the coupling halves
- Gap between the halves equal within 0.2 mm all round
- No clunk on ten starts and reversals

<!-- page 38 -->
## Page 38 — BH16 Boom hoist drive and brake fault

| Possible cause | Part | How often |
|---|---|---|
| Boom hoist emergency brake not releasing | Boom hoist brake | occasional |
| Boom hoist brake slipping | Boom hoist brake | rare |
| Boom angle signal unstable | Boom angle encoder | occasional |

### Boom hoist emergency brake not releasing

**Typical signs.** The boom will not leave its rest or its latch; the motor hums and trips on overload without moving; the calipers on the drum flange stay closed.

**Evidence.** Boom hoist brake eq not releasing; When the fault or warning comes eq at once on command (also seen with other causes)

**Procedure: Restore the boom hoist emergency brake release**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Boom down and latched, trolley parked; Fall protection worn and anchored.

1. Check the oil level and the pressure of the brake hydraulic unit
2. Check the release valve operates on command
3. Replace a failed valve coil or top up and bleed the unit
4. Release and apply the brake five times with the boom latched

**Parts and tools.** Parts: Brake release valve coil; Hydraulic oil of the grade on the unit plate. Tools: Pressure gauge 0–250 bar with test hose; Multimeter; Spanner set.

**Typical time.** About 120 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Release pressure at or above 140 bar
- Both calipers clear the drum flange by about 1 mm when released
- The brake applies in under one second when the command is removed

### Boom hoist brake slipping

**Typical signs.** A raised boom sinks slowly over a shift; oil or grease on the brake disc; the boom angle changes with the drive switched off.

**Evidence.** Boom hoist brake eq slipping

**Procedure: Clean or replace the boom hoist brake pads**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Boom down and latched, trolley parked; Fall protection worn and anchored.

1. Lower the boom onto its rest or latch it up before any work on the brake
2. Find and stop the source of oil on the disc
3. Degrease the disc and replace contaminated or worn pads as a set
4. Set the pad clearance to 1 mm
5. Hold the boom at 45 degrees for ten minutes and watch the angle

**Parts and tools.** Parts: Brake pad set; Brake cleaner. Tools: Vernier caliper; Feeler gauge; Torque wrench 40–200 Nm.

**Typical time.** About 180 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Pad thickness recorded and above 6 mm
- Boom angle changes by less than 0.1 degree in ten minutes with the drive off

**Can lead to.**

- Boom up or down limit switch not made (LS31): A boom that sinks off its upper position leaves the boom-up limit switch.

<!-- page 39 -->
## Page 39 — BH16 Boom hoist drive and brake fault (continued)

### Boom angle signal unstable

**Typical signs.** The figure on the screen jumps while the motion itself is smooth; slowdown comes in the wrong place; the boom stops before its rest.

**Evidence.** Boom angle signal in jumping or no signal

**Procedure: Repair the boom angle encoder**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Boom down and latched, trolley parked; Fall protection worn and anchored.

1. Check the encoder coupling at the boom hinge
2. Check the plug and the cable in the hinge loop
3. Replace the worn or wet part
4. Set the angle to zero with the boom on its rest and raise it once fully

**Parts and tools.** Parts: Boom angle encoder; Encoder coupling; Encoder cable. Tools: Hex key set; Multimeter; Digital angle gauge.

**Typical time.** About 120 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Screen angle within 0.5 degree of the angle gauge at rest and fully raised
- Angle changes smoothly through one full raise and lower

<!-- page 40 -->
## Page 40 — GD17 Gantry drive and storm anchor fault

| Possible cause | Part | How often |
|---|---|---|
| Storm pin not raised | Storm pin | common |
| Storm pin limit switch not made | Storm pin | occasional |
| One gantry motor not driving | Gantry drive | occasional |
| Gantry wheel flange worn or flat-spotted | Gantry wheels | rare |

### Storm pin not raised

**Typical signs.** The gantry will not start; it shows after a storm stand-by or a shift change; one pin still sits in its quay socket; the pin lever is in the down position.

**Evidence.** Storm pins eq lowered; Gantry travel permission eq refused (also seen with other causes)

**Procedure: Raise and secure the storm pin**

Before you start: Work permit issued.

1. Walk both sides and find the pin that is down
2. Clean sand and rust from the socket and the pin
3. Raise the pin and fit its keeper
4. Grease the pin and check the pin-up switch is made

**Parts and tools.** Parts: Pin keeper and chain. Tools: Grease gun; Wire brush; Lever bar.

**Typical time.** About 30 minutes once the crane is safe to work on.

**After the repair, confirm.**

- All storm pins show raised
- Each pin moves freely by hand over its full stroke

### Storm pin limit switch not made

**Typical signs.** The gantry will not start; every pin is up and kept by eye, but the screen shows one neither up nor down; it started after rain or washing; a knock from a vehicle can do the same.

**Evidence.** Storm pins eq mismatch; Gantry travel permission eq refused (also seen with other causes); What happened before the fault first appeared eq rain or washing (also seen with other causes)

**Procedure: Adjust or replace the storm pin limit switch**

Before you start: Work permit issued; Crane isolated, locked out and tagged.

1. Confirm by eye that the pin is fully up and kept
2. Check the switch lever, its roller and the cable gland
3. Set the switch so it changes over in the last 10 mm of pin travel
4. Replace a switch with water inside
5. Lower and raise the pin three times and watch the signal

**Parts and tools.** Parts: Limit switch with roller lever; Cable gland. Tools: Small spanners; Multimeter; Paint marker.

**Typical time.** About 45 minutes once the crane is safe to work on.

**After the repair, confirm.**

- The signal follows the pin on three lower and raise cycles
- Switch housing dry and its gland tight

<!-- page 41 -->
## Page 41 — GD17 Gantry drive and storm anchor fault (continued)

### One gantry motor not driving

**Typical signs.** The crane travels slowly and the other motors on that corner run hot; one motor fan is still while its neighbours spin; a motor protection switch is out in the gantry cabinet.

**Evidence.** Gantry motors eq one not driving; Gantry drive current, side against side eq one side high (also seen with other causes)

**Procedure: Find and restore the gantry motor that is not driving**

Before you start: Work permit issued; Crane isolated, locked out and tagged.

1. Find the tripped motor protection switch and note which motor it feeds
2. Measure the motor windings and their insulation to earth
3. Turn the motor by hand with its brake released to check for a seized bearing or gearbox
4. Replace the motor or free the mechanical fault
5. Reset and compare the currents of all motors on that corner

**Parts and tools.** Parts: Gantry motor; Motor protection switch. Tools: Insulation tester; Multimeter; Clamp meter; Lifting sling.

**Typical time.** About 240 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Winding insulation above 1 megohm to earth
- Currents of the motors on one corner within 10 % of each other
- No motor protection switch trips in thirty minutes of travel

**Can lead to.**

- Gantry legs out of step (GA09): A leg driven by fewer motors falls behind the other leg.

### Gantry wheel flange worn or flat-spotted

**Typical signs.** A steady thump that speeds up with travel speed; bright metal flakes along the quay rail; one wheel flange looks sharp or thin.

**Evidence.** Gantry wheels in flange wear or flat spot

**Procedure: Replace the worn gantry wheel**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Wind below the working limit.

1. Measure the flange thickness and the tread diameter of every wheel in the bogie
2. Jack the bogie at the marked points and support it
3. Change the wheel with its bearings as an assembly
4. Check the new wheel sits square to the rail
5. Travel the full quay length and listen

**Parts and tools.** Parts: Gantry wheel assembly with bearings; Axle keeper plates and bolts. Tools: Flange wear gauge; Hydraulic jack 100 t and stands; Torque wrench 200–800 Nm; Outside caliper.

**Typical time.** About 480 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Flange thickness above 20 mm on every wheel of the bogie
- Tread diameters in one bogie within 2 mm of each other
- No thump over a full travel

**Can lead to.**

- Gantry legs out of step (GA09): Wheels of unequal diameter make one leg travel further per turn.

<!-- page 42 -->
## Page 42 — HV18 High-voltage supply and transformer fault

| Possible cause | Part | How often |
|---|---|---|
| Quay feeder tripped or main switch open | High-voltage supply | occasional |
| One high-voltage phase missing | High-voltage supply | rare |
| Main transformer overheating | Main transformer | occasional |
| Transformer room fan stopped | Main transformer | occasional |

### Quay feeder tripped or main switch open

**Typical signs.** The whole crane goes dark at once and only the battery-backed lights and screens stay on; the neighbouring cranes may still be working.

**Evidence.** High-voltage supply eq absent; Hoist drive DC bus voltage eq low (also seen with other causes); How the trouble has developed eq sudden (also seen with other causes)

**Procedure: Restore the high-voltage supply with the substation**

Before you start: Work permit issued.

1. Tell the control room and ask the substation for the reason of the trip
2. Do not re-close before the reason is known
3. Walk the trailing cable from the quay pit to the reel and look for damage
4. Have the authorised person re-close the feeder
5. Switch on control power and check every drive becomes ready

**Parts and tools.** Parts: none needed. Tools: Radio to the control room; Hand lamp.

**Typical time.** About 60 minutes once the crane is safe to work on.

**After the repair, confirm.**

- High-voltage supply shows present on all three phases
- No protection relay flag left unexplained in the substation log

**Can lead to.**

- UPS running on battery (LV19): With no supply the UPS carries the control system until its battery is empty.

### One high-voltage phase missing

**Typical signs.** Motors growl and several drives trip on supply faults together; lights are dim or uneven; the phase voltages on the power screen are far apart.

**Evidence.** High-voltage supply eq phase missing; Hoist drive DC bus voltage eq low (also seen with other causes); How the trouble has developed eq sudden (also seen with other causes)

**Procedure: Find and replace the blown high-voltage fuse**

Before you start: Work permit issued; Quay feeder isolated, earthed and locked out.

1. Stop all motions and switch off the drives
2. Isolate, test dead and earth the high-voltage switchgear
3. Check all three fuses and their striker pins
4. Replace all three fuses with the rating on the panel
5. Look for the reason: a damaged cable, a wet termination or a slip ring fault
6. Remove the earths and have the feeder re-closed

**Parts and tools.** Parts: High-voltage fuse set of three. Tools: High-voltage tester and earthing set; Insulating gloves of the right class; Insulation tester 5 kV.

**Typical time.** About 180 minutes once the crane is safe to work on.

**After the repair, confirm.**

- The three phase voltages within 2 % of each other
- Insulation of the cable and transformer primary above 100 megohm
- All drives become ready without a supply fault

<!-- page 43 -->
## Page 43 — HV18 High-voltage supply and transformer fault (continued)

### Main transformer overheating

**Typical signs.** A transformer temperature warning; it comes on hot afternoons; the room stays hot although its fan runs; the cooling ducts are furred with dust.

**Evidence.** Main transformer temperature gt 100; Electrical and transformer room air temperature eq high (also seen with other causes); When the fault or warning comes eq hot afternoons (also seen with other causes)

**Procedure: Clean the transformer and reduce its load until it cools**

Before you start: Work permit issued; Quay feeder isolated, earthed and locked out.

1. Ask the control room to slow the work until the temperature falls
2. Isolate, test dead and earth the transformer
3. Vacuum the windings and the cooling ducts from top to bottom
4. Check every connection for heat marks and tighten to the plate torque
5. Clear the room air inlets and outlets
6. Re-energise and log the temperature every ten minutes for an hour

**Parts and tools.** Parts: Room inlet filter mats. Tools: Vacuum cleaner with a plastic nozzle; Torque wrench 40–200 Nm; Infrared thermometer; High-voltage tester and earthing set.

**Typical time.** About 240 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Transformer temperature settles below 90 C in normal work
- No connection more than 10 C hotter than its neighbours

### Transformer room fan stopped

**Typical signs.** The transformer room is quiet and still; no air moves at the outlet; the fan thermostat calls for cooling but nothing starts.

**Evidence.** Transformer room fan eq stopped; Electrical and transformer room air temperature eq high (also seen with other causes)

**Procedure: Restore the transformer room fan**

Before you start: Work permit issued; Crane isolated, locked out and tagged.

1. Check the fan breaker and its thermostat setting, 35 C
2. Spin the fan by hand and listen to the bearings
3. Replace the fan motor or the thermostat
4. Run the fan and feel the air at the outlet grille

**Parts and tools.** Parts: Fan motor; Room thermostat. Tools: Multimeter; Clamp meter; Spanner set.

**Typical time.** About 90 minutes once the crane is safe to work on.

**After the repair, confirm.**

- The fan starts when the thermostat is turned below room temperature
- Fan current within the plate value

**Can lead to.**

- Main transformer overheating (HV18): Without forced air the transformer cannot shed its heat under load.

<!-- page 44 -->
## Page 44 — LV19 Low-voltage and control power fault

| Possible cause | Part | How often |
|---|---|---|
| UPS running on battery | Control system UPS | occasional |
| UPS battery at the end of its life | Control system UPS | occasional |
| 24 V control supply weak or overloaded | 24 V control supply | occasional |

### UPS running on battery

**Typical signs.** The UPS beeps every few seconds; a battery symbol on the cabin screen; the mains input light on the UPS is off while the crane supply is on.

**Evidence.** Control system UPS eq on battery

**Procedure: Restore the UPS input supply**

Before you start: Work permit issued.

1. Note the remaining battery time on the UPS display
2. Check the UPS input breaker and the socket or terminals feeding it
3. Reset the breaker once; if it trips again, measure the input for a short circuit
4. Confirm the UPS returns to mains and starts charging

**Parts and tools.** Parts: UPS input breaker. Tools: Multimeter; Insulated screwdrivers.

**Typical time.** About 30 minutes once the crane is safe to work on.

**After the repair, confirm.**

- The UPS shows on mains and charging
- Battery back above 90 % before the crane is left unattended

**Can lead to.**

- PLC in stop after a power loss (PL20): When the battery runs out the PLC loses power and can stay in stop when power returns.

### UPS battery at the end of its life

**Typical signs.** The control system restarts at every short supply dip; the UPS shows a battery warning; the battery case is swollen or more than four years old.

**Evidence.** Control system UPS eq battery fault

**Procedure: Replace the UPS battery set**

Before you start: Work permit issued; Crane isolated, locked out and tagged.

1. Put the UPS in bypass as its label describes
2. Disconnect and lift out the old battery set
3. Fit the new set, same voltage and capacity, and write the date on it
4. Return the UPS from bypass and run its battery test

**Parts and tools.** Parts: UPS battery set. Tools: Insulated spanners; Multimeter; Battery lifting strap.

**Typical time.** About 60 minutes once the crane is safe to work on.

**After the repair, confirm.**

- The UPS battery test passes
- The control system stays up when the UPS input is switched off for one minute

<!-- page 45 -->
## Page 45 — LV19 Low-voltage and control power fault (continued)

### 24 V control supply weak or overloaded

**Typical signs.** Relays chatter and sensors flicker when a large valve or contactor pulls in; signals come and go in several cabinets; the supply unit is hot or its output light blinks.

**Evidence.** 24 V control supply voltage lt 22; Signals dropping out together eq several unrelated (also seen with other causes)

**Procedure: Find the overload and restore the 24 V supply**

Before you start: Work permit issued; Crane isolated, locked out and tagged.

1. Measure the 24 V at the supply unit and at the furthest cabinet
2. Measure the load current against the unit rating
3. Switch the feeder breakers off one at a time to find a circuit that drags the voltage down
4. Repair the shorted or wet circuit, or replace a supply unit that cannot hold its voltage
5. Set the output to 24.5 V under load

**Parts and tools.** Parts: 24 V supply unit; Electronic feeder breaker. Tools: Multimeter; Clamp meter for direct current.

**Typical time.** About 120 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Between 24 and 25 V at the supply unit and above 23 V at the furthest cabinet
- Load current below 80 % of the unit rating
- No dip below 23 V when the largest contactor pulls in

**Can lead to.**

- Remote I/O station without power (CM13): A remote station drops out when its 24 V falls below what it needs.

<!-- page 46 -->
## Page 46 — PL20 PLC and I/O module fault

| Possible cause | Part | How often |
|---|---|---|
| PLC in stop after a power loss | Crane PLC | rare |
| PLC module failed | Crane PLC | rare |
| Remote I/O module failed or unplugged | Remote I/O module | occasional |

### PLC in stop after a power loss

**Typical signs.** Every motion is refused and the screens show old values; the stop light on the PLC is lit; it began after a supply dip or an outage.

**Evidence.** Crane PLC eq stop; What happened before the fault first appeared eq supply dip or outage (also seen with other causes)

**Procedure: Restart the PLC and find why it stopped**

Before you start: Work permit issued; Spreader landed and ropes slack.

1. Read and write down the entry in the PLC diagnostic buffer
2. Check the 24 V at the PLC and the memory card is seated
3. Set the mode switch to run
4. If it will not run, reload the released program from the crane's backup card
5. Test every emergency stop and limit before work resumes

**Parts and tools.** Parts: PLC memory card with the released program; PLC backup battery. Tools: Service laptop with the crane project; Multimeter.

**Typical time.** About 60 minutes once the crane is safe to work on.

**After the repair, confirm.**

- The PLC shows run with no fault light
- Program version on the screen matches the released version in the crane log
- Emergency stop and hoist upper limit tested and working

### PLC module failed

**Typical signs.** One module shows a red fault light; the PLC stops again within seconds of each restart; started after lightning or water in the cabinet.

**Evidence.** Crane PLC eq module fault

**Procedure: Replace the failed PLC module**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Read which slot is reported in the diagnostic buffer
2. Switch off the rack supply
3. Replace the module with the same type and move the front connector across
4. Switch on and let the PLC load the module settings
5. Test the signals that pass through that module

**Parts and tools.** Parts: PLC module of the same type. Tools: Service laptop with the crane project; Small screwdrivers; Earthing wrist strap.

**Typical time.** About 90 minutes once the crane is safe to work on.

**After the repair, confirm.**

- No fault light on any module in the rack
- The diagnostic buffer shows no new entry after one hour of work

<!-- page 47 -->
## Page 47 — PL20 PLC and I/O module fault (continued)

### Remote I/O module failed or unplugged

**Typical signs.** A handful of signals from one place are wrong while the rest of that station works; one module shows a red fault light; a sensor cable was changed or pinched shortly before.

**Evidence.** Remote I/O modules in channel fault or module missing; Signals dropping out together eq group from one place (also seen with other causes); What happened before the fault first appeared eq part changed (also seen with other causes)

**Procedure: Replace the remote I/O module or clear the shorted channel**

Before you start: Work permit issued; Crane isolated, locked out and tagged.

1. Find the module and channel on the diagnostic screen
2. Unplug the field cable of that channel and see if the fault clears
3. Repair a shorted sensor cable, or replace the module
4. Press the module fully onto its base until it clicks
5. Operate each signal on the module and watch it on the screen

**Parts and tools.** Parts: Remote I/O module of the same type; Sensor cable with moulded plug. Tools: Multimeter; Small screwdrivers.

**Typical time.** About 60 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Every module on the station shows a green light
- Each signal on the changed module follows its sensor

<!-- page 48 -->
## Page 48 — OC21 Operator cabin control fault

| Possible cause | Part | How often |
|---|---|---|
| Joystick signal offset at rest | Operator joystick | occasional |
| Joystick cable or plug failed | Operator joystick | rare |
| Seat switch not made | Operator seat | common |
| Cabin levelling out of position | Operator cabin | rare |

### Joystick signal offset at rest

**Typical signs.** A motion creeps with hands off the lever, or will not start because the lever is not seen at zero; the lever feels loose or does not spring back to the centre; it has grown worse slowly over weeks.

**Evidence.** Joystick signal at rest eq offset; How the trouble has developed eq grew slowly (also seen with other causes)

**Procedure: Replace or re-centre the joystick**

Before you start: Work permit issued; Spreader landed and ropes slack.

1. Watch the raw lever value on the diagnostic screen with hands off
2. Check the return spring and the centre detent
3. Replace the joystick unit if the value at rest is more than 2 % from zero
4. Run the zero-setting routine on the screen
5. Try every motion slowly in both directions

**Parts and tools.** Parts: Joystick unit. Tools: Small screwdrivers; Hex key set.

**Typical time.** About 60 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Lever value at rest within 1 % of zero on both axes
- No motion starts until the lever leaves the centre detent

### Joystick cable or plug failed

**Typical signs.** One lever does nothing at all while the other lever works; the fault comes and goes when the seat is turned or slid; a plug under the armrest is loose.

**Evidence.** Joystick signal at rest eq no signal

**Procedure: Repair the joystick connection**

Before you start: Work permit issued; Spreader landed and ropes slack.

1. Open the armrest cover
2. Check the plug latch and look for broken strands where the cable bends
3. Replace the cable or the plug
4. Move the seat through its full travel while watching the lever value

**Parts and tools.** Parts: Joystick cable with plug. Tools: Small screwdrivers; Multimeter; Cable ties.

**Typical time.** About 45 minutes once the crane is safe to work on.

**After the repair, confirm.**

- The lever value follows the lever smoothly with the seat at both ends of its travel

<!-- page 49 -->
## Page 49 — OC21 Operator cabin control fault (continued)

### Seat switch not made

**Typical signs.** The levers work only when the operator sits heavily or leans back; motions cut out on a bump; common with a light operator or a new seat cushion.

**Evidence.** Operator seat switch eq not made

**Procedure: Adjust or replace the seat switch**

Before you start: Work permit issued; Spreader landed and ropes slack.

1. Lift the seat cushion and inspect the switch and its plug
2. Adjust the switch so it is made with a 40 kg weight on the seat
3. Replace a switch that sticks or a plug with green contacts
4. Never bridge the switch

**Parts and tools.** Parts: Seat switch; Seat switch plug. Tools: Multimeter; Test weight 40 kg; Small spanners.

**Typical time.** About 30 minutes once the crane is safe to work on.

**After the repair, confirm.**

- The switch is made with 40 kg on the seat and opens when the seat is empty
- All motions stop within the set delay when the operator stands up

### Cabin levelling out of position

**Typical signs.** The cabin floor slopes or the cabin rocks when the trolley brakes; the levelling pump runs without effect; an oil streak below a cylinder.

**Evidence.** Cabin levelling in tilted or not responding

**Procedure: Repair the cabin levelling**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Boom down and latched, trolley parked; Fall protection worn and anchored.

1. Park the trolley and keep people out from under the cabin
2. Check the oil level of the levelling unit and look for leaks
3. Replace a leaking cylinder or hose and top up
4. Level the cabin with the manual buttons and check the level sensor zero

**Parts and tools.** Parts: Levelling cylinder; Hydraulic hose; Level sensor. Tools: Spirit level; Spanner set; Oil filling pump with filter.

**Typical time.** About 180 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Cabin floor level within 0.5 degree in both directions
- The cabin returns to level within 10 seconds of a trolley stop

<!-- page 50 -->
## Page 50 — LT22 Lighting and aviation light fault

| Possible cause | Part | How often |
|---|---|---|
| Aviation warning lamp failed | Aviation warning lights | occasional |
| Aviation light circuit without supply | Aviation warning lights | rare |
| Floodlight or its driver failed | Floodlights | common |

### Aviation warning lamp failed

**Typical signs.** One red light on the boom tip or the top frame is dark at night while the others are lit; a lamp monitor message on the screen.

**Evidence.** Aviation warning lights eq one out

**Procedure: Replace the aviation warning lamp**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Fall protection worn and anchored; Wind below the working limit.

1. Report the dark light to the control room as the site rule requires
2. Isolate the lighting circuit
3. Replace the lamp unit and its seal
4. Cover the light sensor to switch the lights on and count them from the quay

**Parts and tools.** Parts: Aviation lamp unit; Lens seal. Tools: Small spanners; Multimeter; Tool lanyards.

**Typical time.** About 90 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Every aviation light is lit with the light sensor covered
- The lamp monitor message has cleared

### Aviation light circuit without supply

**Typical signs.** No red light anywhere on the crane after dusk; the floodlights still work; the light sensor window is painted over, dirty or cracked; it started after other work was done nearby.

**Evidence.** Aviation warning lights eq all out; What happened before the fault first appeared eq other work nearby (also seen with other causes)

**Procedure: Restore the aviation light circuit**

Before you start: Work permit issued; Crane isolated, locked out and tagged.

1. Report it to the control room as the site rule requires
2. Check the circuit breaker and the earth leakage switch
3. Clean the light sensor and cover it: the lights must come on
4. Replace the sensor or the contactor that does not switch

**Parts and tools.** Parts: Light sensor; Lighting contactor. Tools: Multimeter; Insulation tester; Soft cloth.

**Typical time.** About 60 minutes once the crane is safe to work on.

**After the repair, confirm.**

- All aviation lights come on within one minute of covering the sensor
- Lights go off again in daylight

<!-- page 51 -->
## Page 51 — LT22 Lighting and aviation light fault (continued)

### Floodlight or its driver failed

**Typical signs.** A dark patch on the ship or the quay at night; one fitting flickers or glows weakly; water inside a fitting; it started after rain or washing.

**Evidence.** Boom and trolley floodlights in some out or flickering

**Procedure: Replace the floodlight or its driver**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Boom down and latched, trolley parked; Fall protection worn and anchored; Wind below the working limit.

1. Note which fittings are dark from the quay
2. Isolate the lighting circuit
3. Replace the driver, or the whole fitting if water got in
4. Seal the cable entry and aim the fitting at its mark

**Parts and tools.** Parts: Floodlight fitting; Lamp driver; Cable gland. Tools: Spanner set; Multimeter; Tool lanyards.

**Typical time.** About 90 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Every floodlight is lit and steady
- No dark patch on the quay lanes under the crane

<!-- page 52 -->
## Page 52 — LB23 Lubrication system fault

| Possible cause | Part | How often |
|---|---|---|
| Grease reservoir empty | Central lubrication | common |
| Grease pump not cycling | Central lubrication | occasional |
| Grease line blocked or broken | Central lubrication | occasional |

### Grease reservoir empty

**Typical signs.** A low-level message that has been acknowledged for days; the follower plate sits at the bottom of the reservoir; no fresh grease collar at the bearings.

**Evidence.** Grease reservoir eq empty; Fresh grease at the bearing seals eq dry everywhere (also seen with other causes)

**Procedure: Refill the grease reservoir and bleed the pump**

Before you start: Work permit issued.

1. Fill through the filler nipple with the grease on the reservoir label, never by opening the lid
2. Open the bleed screw until grease comes without air
3. Start an extra lubrication cycle
4. Check fresh grease appears at the furthest bearing

**Parts and tools.** Parts: Grease of the grade on the reservoir label. Tools: Filling pump with clean hose; Rags.

**Typical time.** About 45 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Reservoir level at the upper mark
- The cycle indicator pin on the last distributor moves during the extra cycle

**Can lead to.**

- Hoist drum coupling worn to its limit (CG25): A drum coupling that runs without grease wears to its limit quickly.

### Grease pump not cycling

**Typical signs.** A lubrication cycle message on the screen; the reservoir level has not dropped for weeks; no fresh grease collar at the bearings.

**Evidence.** Central grease pump eq not cycling; Fresh grease at the bearing seals eq dry everywhere (also seen with other causes)

**Procedure: Restore the grease pump**

Before you start: Work permit issued; Crane isolated, locked out and tagged.

1. Check the pump breaker and the timer setting: 4 minutes every 2 running hours
2. Start a cycle by hand and listen to the motor
3. Check the pressure at the pump outlet reaches 150 bar
4. Replace a pump element or motor that does not build pressure

**Parts and tools.** Parts: Pump element; Pump motor. Tools: Pressure gauge 0–400 bar; Multimeter; Spanner set.

**Typical time.** About 90 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Outlet pressure reaches 150 bar within one cycle
- The cycle switch on the main distributor reports a full cycle

**Can lead to.**

- Gantry wheel flange worn or flat-spotted (GD17): Wheel flanges and bearings that get no grease wear fast.

<!-- page 53 -->
## Page 53 — LB23 Lubrication system fault (continued)

### Grease line blocked or broken

**Typical signs.** Grease drips from a pipe or lies in a heap on a walkway; the pump relief valve spits grease; one bearing is dry while its neighbours are fed.

**Evidence.** Grease lines and distributors in blocked or broken line; Fresh grease at the bearing seals eq dry at one point

**Procedure: Repair the grease line or distributor**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Fall protection worn and anchored.

1. Follow the line from the dry point back to its distributor
2. Replace a crushed, broken or rubbed-through line
3. Loosen the outlets of a blocked distributor one by one to find the outlet that will not pass grease
4. Replace the distributor or free the blocked bearing point
5. Run an extra cycle and check each outlet

**Parts and tools.** Parts: Grease line with fittings; Progressive distributor. Tools: Spanner set; Hand grease gun; Pipe cutter.

**Typical time.** About 120 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Every outlet of the repaired distributor gives grease in one cycle
- The relief valve stays closed through the cycle

**Can lead to.**

- Trolley wheel flange wear or rail joint step (TR08): A trolley wheel flange that runs dry on the rail wears quickly.

<!-- page 54 -->
## Page 54 — GB24 Hoist gearbox fault

| Possible cause | Part | How often |
|---|---|---|
| Gearbox oil low or leaking at a seal | Hoist gearbox | occasional |
| Gearbox oil overheating | Hoist gearbox | occasional |
| Gearbox bearing or gear wear | Hoist gearbox | rare |
| Gearbox oil contaminated or degraded | Hoist gearbox | occasional |

### Gearbox oil low or leaking at a seal

**Typical signs.** Oil on the gearbox feet or in the drip tray; the sight glass shows air; a wet streak under the input or output shaft seal.

**Evidence.** Hoist gearbox oil level eq low

**Procedure: Stop the leak and top up the gearbox oil**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Clean the gearbox and find the highest wet point
2. Clear the breather: a blocked breather pushes oil past the seals
3. Replace the leaking seal or tighten the leaking cover to its torque
4. Top up to the middle of the sight glass with the oil on the plate
5. Run for thirty minutes and look again

**Parts and tools.** Parts: Shaft seal; Breather; Gear oil of the grade on the plate. Tools: Oil filling pump with filter; Seal driver; Torque wrench 40–200 Nm; Drip tray and absorbent pads.

**Typical time.** About 240 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Oil level in the middle of the sight glass with the gearbox at rest
- No fresh oil at the repaired point after thirty minutes

**Can lead to.**

- Gearbox oil overheating (GB24): With too little oil the gears run hot.

### Gearbox oil overheating

**Typical signs.** A gearbox temperature warning in heavy work; the housing is too hot to keep a hand on; the oil cooler fins are matted with dust or its fan is still.

**Evidence.** Hoist gearbox oil temperature gt 85

**Procedure: Restore gearbox cooling**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Let the gearbox cool with the hoist at rest
2. Blow the oil cooler fins clean from the clean side
3. Check the cooler fan and the oil circulation pump run
4. Replace the oil filter if its indicator shows red
5. Resume work and log the temperature

**Parts and tools.** Parts: Oil filter element; Cooler fan motor. Tools: Compressed air lance; Infrared thermometer; Filter strap wrench.

**Typical time.** About 90 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Oil temperature settles below 75 C in normal work
- Oil leaving the cooler at least 8 C cooler than oil entering it

**Can lead to.**

- Gearbox oil contaminated or degraded (GB24): Oil that has been overheated turns dark and loses its film strength.

<!-- page 55 -->
## Page 55 — GB24 Hoist gearbox fault (continued)

### Gearbox bearing or gear wear

**Typical signs.** The noise or vibration grows with hoist speed; a rumble or a regular knock; the walkway trembles near the gearbox; bright flakes on the magnetic drain plug.

**Evidence.** Hoist gearbox magnetic plug at the last oil check eq metal flakes; Hoist gearbox vibration and noise in raised or knocking (also seen with other causes); Hoist motor current for the load carried eq high (also seen with other causes)

**Procedure: Inspect the gearbox and plan its repair**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Take the crane out of heavy work until the gearbox is inspected
2. Measure vibration at each bearing housing and record it
3. Pull the magnetic plug and take an oil sample
4. Open the inspection cover and look at the tooth flanks
5. Replace the bearing or exchange the gearbox as the findings require

**Parts and tools.** Parts: Bearing set; Inspection cover gasket; Gear oil of the grade on the plate. Tools: Vibration meter; Stethoscope or listening rod; Inspection lamp; Oil sample bottle.

**Typical time.** About 480 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Vibration at every bearing housing below 4.5 mm/s
- No new flakes on the magnetic plug after one week
- No knock at any hoist speed, with and without load

### Gearbox oil contaminated or degraded

**Typical signs.** The oil in the sight glass is cloudy like milk or dark with a burnt smell; foam on the oil; water drops inside the filler cap.

**Evidence.** Hoist gearbox oil in the sight glass in milky or dark burnt

**Procedure: Change the gearbox oil and stop the water getting in**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Drain the oil warm into a marked container
2. Find how water entered: breather, cover seal or a leaking cooler
3. Flush with a small quantity of new oil and drain again
4. Fit a new filter and breather and fill to the middle of the sight glass
5. Take a sample after one week

**Parts and tools.** Parts: Gear oil of the grade on the plate; Oil filter element; Breather with drying insert. Tools: Oil drain pump and container; Oil filling pump with filter; Oil sample bottle.

**Typical time.** About 240 minutes once the crane is safe to work on.

**After the repair, confirm.**

- New oil clear and bright in the sight glass after one hour of running
- Water content of the one-week sample below 0.05 %

**Can lead to.**

- Gearbox bearing or gear wear (GB24): Water or burnt oil no longer protects bearings and tooth flanks.

<!-- page 56 -->
## Page 56 — CG25 Hoist coupling fault

| Possible cause | Part | How often |
|---|---|---|
| Hoist motor coupling element worn | Hoist motor coupling | occasional |
| Hoist drum coupling worn to its limit | Hoist drum coupling | rare |
| Hoist motor and gearbox out of line | Hoist motor coupling | rare |

### Hoist motor coupling element worn

**Typical signs.** A clunk each time the motion starts or reverses; rubber crumbs under the coupling guard; red dust inside the guard; the brake disc on the coupling wobbles slightly.

**Evidence.** Hoist motor coupling in backlash or element broken

**Procedure: Replace the hoist motor coupling element**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Remove the coupling guard
2. Turn one half against the other by hand and measure the play
3. Slide the motor back on its base and replace the elastic element
4. Re-align the motor and tighten the base bolts to 400 Nm
5. Check the brake disc run-out and refit the guard

**Parts and tools.** Parts: Coupling elastic element; Coupling bolts and lock nuts. Tools: Dial gauge with magnetic base; Straightedge and feeler gauge; Torque wrench 200–800 Nm; Jacking bolts.

**Typical time.** About 240 minutes once the crane is safe to work on.

**After the repair, confirm.**

- No play by hand between the coupling halves
- Brake disc run-out below 0.1 mm
- No clack on ten hoist starts and reversals

**Can lead to.**

- Hoist encoder coupling loose (HS03): Backlash and vibration at the motor shake the small encoder coupling loose.

### Hoist drum coupling worn to its limit

**Typical signs.** The wear pointer on the drum coupling has reached its limit mark; a creak from the drum end at each start; dry or rusty grease at the coupling seal.

**Evidence.** Hoist drum coupling wear pointer eq at limit

**Procedure: Replace the hoist drum coupling**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack; Fall protection worn and anchored.

1. Take the crane out of service: this coupling carries the whole load
2. Land the spreader and take the ropes off the drum or secure them
3. Support the drum and remove the coupling
4. Fit the new coupling, fill it with grease and set the wear pointer to zero
5. Lift a test load and listen at the drum end

**Parts and tools.** Parts: Drum coupling; Coupling seal; Coupling grease. Tools: Drum support stands; Hydraulic puller; Torque wrench 200–800 Nm; Grease gun.

**Typical time.** About 720 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Wear pointer at the zero mark
- Fresh grease shows at the seal all round
- A rated test load is lifted and held without noise

<!-- page 57 -->
## Page 57 — CG25 Hoist coupling fault (continued)

### Hoist motor and gearbox out of line

**Typical signs.** The noise or vibration grows with hoist speed; the coupling runs warm; loose or cracked paint at the motor base bolts; it began after a repair on that assembly.

**Evidence.** Hoist motor to gearbox alignment eq misaligned; Hoist gearbox vibration and noise eq raised (also seen with other causes); What happened before the fault first appeared eq part changed (also seen with other causes)

**Procedure: Re-align the hoist motor to the gearbox**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Loosen the motor base bolts
2. Measure the offset and the angle with dial gauges or a laser tool
3. Shim and move the motor until both are within 0.1 mm
4. Tighten the base bolts to 400 Nm in a cross pattern and measure again
5. Mark the bolts with paint

**Parts and tools.** Parts: Stainless shim set; Base bolts and washers. Tools: Laser alignment tool or two dial gauges; Torque wrench 200–800 Nm; Jacking bolts.

**Typical time.** About 240 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Offset and angular error within 0.1 mm after final tightening
- Coupling no more than warm after an hour of work

**Can lead to.**

- Hoist motor coupling element worn (CG25): A coupling that works at an angle chews up its elastic element.
- Gearbox bearing or gear wear (GB24): Misalignment loads the gearbox input bearing sideways.

<!-- page 58 -->
## Page 58 — MV26 Machinery house ventilation and air conditioning fault

| Possible cause | Part | How often |
|---|---|---|
| Machinery house ventilation fan stopped | Machinery house ventilation | occasional |
| Machinery house inlet filters blocked | Machinery house ventilation | common |
| Electrical room air conditioner not cooling | Electrical room air conditioner | occasional |

### Machinery house ventilation fan stopped

**Typical signs.** The machinery house is hot and stuffy; the roof fan is silent on a warm day; a room temperature warning on the screen.

**Evidence.** Machinery house ventilation fan eq stopped; Machinery house air temperature eq high (also seen with other causes)

**Procedure: Restore the machinery house fan**

Before you start: Work permit issued; Crane isolated, locked out and tagged.

1. Check the fan breaker and overload relay
2. Check the room thermostat is set to 30 C
3. Turn the fan by hand and check the belt, if fitted
4. Replace the motor, belt or thermostat
5. Run the fan and feel the draught at the inlet louvres

**Parts and tools.** Parts: Fan motor; Fan belt; Room thermostat. Tools: Multimeter; Clamp meter; Spanner set.

**Typical time.** About 120 minutes once the crane is safe to work on.

**After the repair, confirm.**

- The fan starts when the thermostat is turned down
- Room temperature within 10 C of the outside air after one hour

**Can lead to.**

- Gearbox oil overheating (GB24): In a house without air changes the gearbox cannot shed its heat.

### Machinery house inlet filters blocked

**Typical signs.** The machinery house is hot and stuffy; the room stays hot although its fan runs; the doors are hard to open because the fan pulls a vacuum; the inlet filter is caked with dust and salt.

**Evidence.** Machinery house inlet filters eq blocked; Machinery house air temperature eq high (also seen with other causes)

**Procedure: Change the machinery house inlet filters**

Before you start: Work permit issued.

1. Remove the filter panels one bay at a time
2. Fit new panels with the air-flow arrow pointing inwards
3. Wash the louvres and clear the drain holes
4. Write the date on the panel frames

**Parts and tools.** Parts: Inlet filter panels. Tools: Vacuum cleaner; Water hose; Dust mask.

**Typical time.** About 60 minutes once the crane is safe to work on.

**After the repair, confirm.**

- The doors open without effort with the fan running
- Room temperature within 10 C of the outside air after one hour

<!-- page 59 -->
## Page 59 — MV26 Machinery house ventilation and air conditioning fault (continued)

### Electrical room air conditioner not cooling

**Typical signs.** The electrical room is warm and damp; water on the floor under the indoor unit; several drives warn of high cabinet temperature; it comes on hot afternoons.

**Evidence.** Electrical room air conditioner in not cooling or water leak; Electrical and transformer room air temperature eq high (also seen with other causes); When the fault or warning comes eq hot afternoons (also seen with other causes)

**Procedure: Restore the electrical room air conditioner**

Before you start: Work permit issued.

1. Open the room door for air and tell the control room the drives may need reduced work
2. Clean the indoor filter and the outdoor coil
3. Clear the condensate drain and its trap
4. Have a certified refrigeration technician check the gas charge and compressor
5. Set the room to 24 C and close the door

**Parts and tools.** Parts: Air conditioner filter; Condensate drain hose. Tools: Water hose with soft spray; Wet vacuum cleaner; Room thermometer.

**Typical time.** About 120 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Room temperature between 20 and 26 C two hours after the repair
- Condensate drips outside and the floor stays dry
- Air leaving the indoor unit at least 8 C colder than room air

**Can lead to.**

- PLC module failed (PL20): Heat and condensation in the room make electronic modules fail.
- UPS battery at the end of its life (LV19): Batteries age quickly in a hot room.

<!-- page 60 -->
## Page 60 — FD27 Fire detection fault

| Possible cause | Part | How often |
|---|---|---|
| Fire alarm raised on the crane | Fire detection | rare |
| Smoke detector dirty or failed | Fire detection | occasional |
| Fire panel supply or battery fault | Fire detection | rare |

### Fire alarm raised on the crane

**Typical signs.** Sounders and beacons are running; the panel names a zone in the machinery house or the electrical room; smoke or a hot smell may be present.

**Evidence.** Fire detection panel eq alarm

**Procedure: Respond to the fire alarm**

Before you start: no special precondition.

1. Treat every alarm as real: stop work, land the load if it is safe, and leave by the marked route
2. Call the control room and give the zone shown on the panel
3. Do not use the elevator and do not open the door of the zone
4. After the fire team clears the crane, find what set off the detector
5. Reset the panel only with the supervisor's agreement

**Parts and tools.** Parts: none needed. Tools: Radio to the control room.

**Typical time.** About 60 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Panel back to normal with the cause written in the crane log
- Any discharged extinguisher replaced before work resumes

### Smoke detector dirty or failed

**Typical signs.** The fire panel beeps but no alarm sounds; a fault light and one detector named on the display; it started after other work was done nearby; grinding, welding or sweeping leaves dust in the detector.

**Evidence.** Fire detection panel eq detector fault

**Procedure: Clean or replace the smoke detector**

Before you start: Work permit issued; Fall protection worn and anchored.

1. Tell the control room the zone is under maintenance
2. Twist the named detector off its base
3. Replace it with the same type; clean detectors only as their maker allows
4. Test it with test smoke and watch the panel
5. Return the zone to normal

**Parts and tools.** Parts: Smoke detector of the same type. Tools: Detector test smoke; Detector removal pole.

**Typical time.** About 30 minutes once the crane is safe to work on.

**After the repair, confirm.**

- The panel shows the alarm from the new detector within 30 seconds of the test smoke
- No fault light after the test is reset

<!-- page 61 -->
## Page 61 — FD27 Fire detection fault (continued)

### Fire panel supply or battery fault

**Typical signs.** The power light on the panel is amber; the fire panel beeps but no alarm sounds; it beeps after every supply interruption; the standby batteries carry a date more than four years old.

**Evidence.** Fire detection panel eq supply fault; What happened before the fault first appeared eq supply dip or outage (also seen with other causes)

**Procedure: Restore the fire panel supply**

Before you start: Work permit issued.

1. Check the panel feeder breaker and fuse
2. Measure the charger output: 27 to 28 V
3. Replace both standby batteries together and date them
4. Switch the feeder off for one minute and confirm the panel keeps running

**Parts and tools.** Parts: Standby battery pair; Panel fuse. Tools: Multimeter; Small screwdrivers.

**Typical time.** About 45 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Power light green
- The panel runs on its batteries for one minute with the feeder off and reports it

<!-- page 62 -->
## Page 62 — EL28 Elevator fault

| Possible cause | Part | How often |
|---|---|---|
| Elevator landing door lock not made | Elevator | common |
| Elevator safety gear tripped | Elevator | rare |
| Elevator trailing cable snagged | Elevator | occasional |

### Elevator landing door lock not made

**Typical signs.** The car will not leave a landing; a door looks shut but can be rattled; grit in the door track or a bent lock keeper.

**Evidence.** Elevator landing doors eq not locked

**Procedure: Clean and adjust the landing door lock**

Before you start: Work permit issued; Crane isolated, locked out and tagged.

1. Put the elevator in inspection mode
2. Clean the door track and the lock keeper
3. Adjust the keeper so the lock bolt enters by at least 7 mm
4. Check the lock contact opens before the door can be pulled open
5. Open and close every landing door three times

**Parts and tools.** Parts: Door lock with contact; Door track rollers. Tools: Steel rule; Small spanners; Multimeter; Brush.

**Typical time.** About 60 minutes once the crane is safe to work on.

**After the repair, confirm.**

- The car cannot start with any landing door unlocked
- The lock bolt enters by at least 7 mm on every landing

### Elevator safety gear tripped

**Typical signs.** The car is stuck between landings and will not move either way; it happened with a jolt on the way down; the overspeed device shows its red flag.

**Evidence.** Elevator safety gear eq tripped

**Procedure: Release the passengers and have the safety gear reset**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Fall protection worn and anchored.

1. Speak to anyone in the car and call the control room
2. Bring passengers out only by the rescue procedure posted at the machine
3. Keep the elevator locked off until the authorised elevator technician has examined rack, pinion and safety gear
4. Reset the safety gear as its label describes
5. Run empty over the full height before releasing it for use

**Parts and tools.** Parts: Overspeed device seal. Tools: Rescue kit kept at the elevator machine; Radio.

**Typical time.** About 180 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Examination and reset entered in the elevator log
- A drop test with the test load passes
- A full empty run up and down without noise or jolt

<!-- page 63 -->
## Page 63 — EL28 Elevator fault (continued)

### Elevator trailing cable snagged

**Typical signs.** It happens at the same place every time; the trailing cable hangs outside its basket or guides; it follows strong wind.

**Evidence.** Elevator trailing cable eq snagged; What happened before the fault first appeared eq strong wind (also seen with other causes)

**Procedure: Free and secure the elevator trailing cable**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Fall protection worn and anchored; Wind below the working limit.

1. Lock the elevator off
2. Free the cable and inspect its sheath over the full length
3. Replace a cable with a cut or crushed sheath
4. Straighten or replace bent cable guides
5. Run the full height slowly and watch the cable from the leg platform

**Parts and tools.** Parts: Trailing cable; Cable guide. Tools: Insulation tester; Spanner set; Tool lanyards.

**Typical time.** About 150 minutes once the crane is safe to work on.

**After the repair, confirm.**

- The cable lays into its basket over the full travel
- Insulation between cores and to earth above 1 megohm

<!-- page 64 -->
## Page 64 — TL29 Trim, list and skew system fault

| Possible cause | Part | How often |
|---|---|---|
| Trim, list and skew cylinder leaking and drifting | Trim, list and skew system | occasional |
| Trim, list and skew valve not switching | Trim, list and skew system | occasional |
| Trim, list and skew position sensor out of range | Trim, list and skew system | occasional |

### Trim, list and skew cylinder leaking and drifting

**Typical signs.** The spreader slowly tilts or turns by itself and the operator corrects it again and again; an oil streak below a cylinder; the pump runs far more often than it used to.

**Evidence.** Trim, list and skew cylinders eq drifting; Spreader level when hanging free eq tilted (also seen with other causes)

**Procedure: Reseal or replace the drifting cylinder**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack; Fall protection worn and anchored.

1. Bring all cylinders to mid-stroke and mark the rods
2. After ten minutes see which rod has moved
3. Take the rope load off that cylinder and lock it mechanically
4. Replace the cylinder or its seals and holding valve
5. Bleed the circuit and repeat the ten-minute test

**Parts and tools.** Parts: Cylinder seal kit; Load-holding valve; Hydraulic oil of the grade on the tank plate. Tools: Steel rule and paint marker; Pressure gauge 0–250 bar with test hose; Spanner set; Drip tray and absorbent pads.

**Typical time.** About 300 minutes once the crane is safe to work on.

**After the repair, confirm.**

- No rod moves more than 2 mm in ten minutes under the empty spreader
- The pump rests for at least fifteen minutes between starts

**Can lead to.**

- Hoist ropes unequal in length (RP05): A cylinder that creeps changes the rope length at one corner and the spreader hangs tilted.

### Trim, list and skew valve not switching

**Typical signs.** One of trim, list or skew does not answer the cabin switch while the other two work; the spreader cannot be squared to a ship that lies tilted.

**Evidence.** Trim, list and skew cylinders eq not moving

**Procedure: Replace the valve or coil of the function that does not move**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack; Fall protection worn and anchored.

1. Operate the function and listen for the valve
2. Measure the coil and check its plug lamp
3. Push the manual override: if the cylinder moves, the fault is electrical
4. Replace the coil, or the valve if the override does nothing
5. Operate all three functions to both ends

**Parts and tools.** Parts: Directional valve; Valve coil. Tools: Multimeter; Hex key set; Drip tray and absorbent pads.

**Typical time.** About 90 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Trim, list and skew each reach both ends of their range
- Each returns to the zero mark on the home command

<!-- page 65 -->
## Page 65 — TL29 Trim, list and skew system fault (continued)

### Trim, list and skew position sensor out of range

**Typical signs.** The home command leaves the spreader visibly out of square; the screen shows a cylinder position that cannot be true; it began after a repair on that assembly.

**Evidence.** Trim, list and skew position signal eq out of range; What happened before the fault first appeared eq part changed (also seen with other causes)

**Procedure: Replace and zero the cylinder position sensor**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack; Fall protection worn and anchored.

1. Compare each rod position by steel rule with the value on the screen
2. Check the sensor cable and plug of the one that disagrees
3. Replace the sensor
4. Set all cylinders to their mid-stroke marks and store the zero
5. Hang the empty spreader and check it is level

**Parts and tools.** Parts: Cylinder position sensor; Sensor cable with moulded plug. Tools: Steel rule; Multimeter; Spirit level.

**Typical time.** About 120 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Screen position within 3 mm of the measured rod position on every cylinder
- The empty spreader hangs level after the home command

<!-- page 66 -->
## Page 66 — SN30 Snag protection fault

| Possible cause | Part | How often |
|---|---|---|
| Snag: spreader or container caught while hoisting | Snag protection | rare |
| Snag protection accumulator pressure low | Snag protection | occasional |
| Snag cylinder not at its home position | Snag protection | occasional |

### Snag: spreader or container caught while hoisting

**Typical signs.** A bang and a sudden hoist stop while lifting out of a ship's cell; the rope load jumped far above the container weight; the snag cylinders have let rope out.

**Evidence.** Snag protection eq tripped

**Procedure: Recover from a snag and inspect the load path**

Before you start: Work permit issued; Spreader landed and ropes slack.

1. Do not hoist again; lower a little to free the container if the ship's side confirms it is safe
2. Land the load and take the crane out of service
3. Inspect ropes, rope ends, sheaves, the headblock and the spreader frame for damage
4. Reset the snag cylinders to home and check the accumulator pressure
5. Lift a light container slowly before normal work

**Parts and tools.** Parts: none needed. Tools: Rope caliper; Hand lamp; Binoculars.

**Typical time.** About 180 minutes once the crane is safe to work on.

**After the repair, confirm.**

- The inspection is recorded and signed by the supervisor
- Snag protection shows ready with all cylinders home
- A slow test lift shows equal load on the four corners within 10 %

**Can lead to.**

- Hoist rope past its discard limit (RP05): The shock load of a snag can break wires and deform the rope.
- Snag cylinder not at its home position (SN30): After a release the cylinders stay out until they are reset.

### Snag protection accumulator pressure low

**Typical signs.** Snag protection reports not ready; it is worst at the start of a shift; the pressure falls overnight; the pump runs far more often than it used to.

**Evidence.** Snag protection accumulator pressure lt 180; When the fault or warning comes eq first thing in shift (also seen with other causes)

**Procedure: Restore the snag protection pressure**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Check the oil level and look for leaks at the cylinders and the valve block
2. Check the gas pre-charge of each accumulator: 120 bar with the oil side empty
3. Have a trained person recharge with nitrogen only, or replace the accumulator bladder
4. Start the pump and time the charge to 200 bar
5. Watch the pressure for thirty minutes with the pump off

**Parts and tools.** Parts: Accumulator bladder kit; Hydraulic oil of the grade on the tank plate. Tools: Nitrogen charging set with gauge; Pressure gauge 0–400 bar; Spanner set.

**Typical time.** About 150 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Oil pressure reaches 200 bar and the pump stops
- Pressure falls by less than 5 bar in thirty minutes with the pump off

<!-- page 67 -->
## Page 67 — SN30 Snag protection fault (continued)

### Snag cylinder not at its home position

**Typical signs.** The hoist is limited to slow speed; one corner of the spreader hangs low; a cylinder rod behind the machinery house shows more bright metal than the others.

**Evidence.** Snag cylinders in extended or mismatch; Spreader level when hanging free eq tilted (also seen with other causes)

**Procedure: Return the snag cylinders to home**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Land the spreader so the ropes are slack
2. Run the reset sequence from the maintenance panel
3. If one cylinder does not return, check its valve and its home sensor, gap 3 mm
4. Replace the faulty valve or sensor
5. Hang the empty spreader and check it is level

**Parts and tools.** Parts: Proximity sensor; Valve coil. Tools: Feeler gauge; Multimeter; Spanner set.

**Typical time.** About 90 minutes once the crane is safe to work on.

**After the repair, confirm.**

- All snag cylinders show home
- Full hoist speed is available
- The empty spreader hangs level

<!-- page 68 -->
## Page 68 — LS31 Travel limit fault

| Possible cause | Part | How often |
|---|---|---|
| Hoist end limit switch stuck or its striker moved | Hoist limit switches | occasional |
| Hoist position out of step with the geared limit switch | Hoist limit switches | occasional |
| Trolley end limit switch struck out of place | Trolley limit switches | occasional |
| Boom up or down limit switch not made | Boom limit switches | occasional |

### Hoist end limit switch stuck or its striker moved

**Typical signs.** The hoist refuses one direction although the spreader is far from the end; the limit shows made on the screen all the time; a weight-operated switch hangs on a twisted chain; it follows strong wind.

**Evidence.** Hoist end limit switches in upper stuck or lower stuck; What happened before the fault first appeared eq strong wind (also seen with other causes)

**Procedure: Free or replace the hoist end limit switch**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack; Fall protection worn and anchored.

1. Find which limit is shown as made
2. Check its lever, weight, chain or striker for a jam
3. Replace a switch that does not spring back
4. Set the upper limit to stop the headblock 2 m below the trolley frame
5. Run slowly into each limit twice

**Parts and tools.** Parts: Limit switch with lever; Weight chain and shackle. Tools: Measuring tape; Small spanners; Multimeter.

**Typical time.** About 90 minutes once the crane is safe to work on.

**After the repair, confirm.**

- The hoist stops 2 m below the trolley frame at slow speed and still clear of it at full speed
- Both limits show clear in mid-travel

### Hoist position out of step with the geared limit switch

**Typical signs.** Slowdown comes in the wrong place; a position comparison message; it began after rope work.

**Evidence.** Hoist position against the geared limit switch eq offset; What happened before the fault first appeared eq part changed (also seen with other causes)

**Procedure: Re-reference the hoist position**

Before you start: Work permit issued; Spreader landed and ropes slack.

1. Land the empty spreader on the quay at the reference mark
2. Check the geared limit switch drive coupling or chain is tight
3. Store the reference height on the maintenance screen
4. Reset the cams of the geared limit switch to their marks
5. Hoist to the upper slowdown and compare with the height table in the cabin

**Parts and tools.** Parts: Limit switch drive coupling. Tools: Hex key set; Measuring tape or laser distance meter.

**Typical time.** About 60 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Screen height within 50 mm of the measured height at the quay and at the upper slowdown
- Slowdown and stop act at the heights in the cabin table

<!-- page 69 -->
## Page 69 — LS31 Travel limit fault (continued)

### Trolley end limit switch struck out of place

**Typical signs.** The trolley is refused in one direction in the middle of the girder, or reaches the buffers without slowing; a bent switch lever or striker plate at the girder end.

**Evidence.** Trolley end limit switches in stuck made or not made at end

**Procedure: Reset the trolley end limit switch**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Boom down and latched, trolley parked; Fall protection worn and anchored.

1. Travel slowly to the end concerned and stop short of it
2. Straighten or replace the striker plate and the switch lever
3. Set the stop limit to act 1.5 m before the buffer and the slowdown 6 m before it
4. Run into the limits at slow speed, then at full speed

**Parts and tools.** Parts: Limit switch with roller lever; Striker plate. Tools: Measuring tape; Spanner set; Paint marker.

**Typical time.** About 90 minutes once the crane is safe to work on.

**After the repair, confirm.**

- From full speed the trolley stops at least 0.5 m before the buffer
- The limit shows clear everywhere between the ends

### Boom up or down limit switch not made

**Typical signs.** The boom reaches its end but the drive keeps pushing until it times out; trolley travel onto the boom is refused; the switch target at the hinge is bent.

**Evidence.** Boom up and down limit switches in up not made or down not made; Trolley travel onto the boom eq refused (also seen with other causes)

**Procedure: Adjust the boom end limit switch**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Fall protection worn and anchored; Wind below the working limit.

1. Bring the boom to the end concerned and confirm the position by eye
2. Check the switch, its target and its cable at the hinge
3. Set the gap to 4 mm and lock the bracket
4. Raise and lower the boom once fully

**Parts and tools.** Parts: Proximity sensor; Sensor bracket. Tools: Feeler gauge; Spanner set; Paint marker.

**Typical time.** About 60 minutes once the crane is safe to work on.

**After the repair, confirm.**

- Up and down limits each show made at their end and clear in between
- The boom drive stops without a time-out at both ends

<!-- page 70 -->
## Page 70 — Periodic inspections

### Hoist brake inspection

**How often.** Weekly.

1. Watch both brakes open and close on a hoist command without load: full stroke, both together
2. Measure the lining thickness on both shoes of each brake; plan replacement below 6 mm, replace below 5 mm
3. Look for oil under each thruster and for blue marks or scoring on the discs
4. Check the brake-open and wear switches are tight and their cams marked

**Helps to prevent.** Hoist brake lining worn (HB01); Hoist brake thruster not lifting (HB01); Hoist brake limit switch out of adjustment (HB01).

### Rope inspection: hoist, trolley and boom

**How often.** Every 250 running hours.

1. Run each rope past a fixed point at slow speed and look for broken wires, kinks, flat spots and rust
2. Measure the rope diameter at the drum crossover zones and at the sheaves used most
3. Check every rope lies in its groove and the drum turns are tight and even
4. Check the rope ends, clamps and the trolley rope tensioner position
5. Record the findings against the discard criteria of the rope standard used by the terminal

**Helps to prevent.** Hoist rope past its discard limit (RP05); Rope out of its sheave groove or crossed on the drum (RP05); Trolley rope tension lost (TR08); Boom hoist rope slack (BM12).

### Spreader service

**How often.** Weekly.

1. Land the spreader on stands and clean the corners
2. Grease the twistlocks and turn them ten times; check each head with the wear gauge
3. Check every landing pin moves freely and springs back
4. Check hoses, cylinders and the oil level; wipe and look again after cycling every function
5. Check the slide pads and grease the telescope beams
6. Check the spreader plug, its seal and its latch

**Helps to prevent.** Twistlock mechanically jammed (SP06); Landing pin or its sensor stuck (SP06); Spreader hydraulic oil low or leaking (SP06); Telescope beams binding on worn slide pads (ST07); Spreader cable or connector fault (SP06).

<!-- page 71 -->
## Page 71 — Periodic inspections (continued)

### Air filters: motor blowers, drive cabinets and machinery house

**How often.** Every 250 running hours.

1. Change or clean the hoist motor blower inlet filters
2. Change the filter mats in the drive cabinet doors and roof outlets
3. Change the machinery house inlet panels when they are grey over more than half their face
4. Check every fan runs and air can be felt at each outlet

**Helps to prevent.** Hoist motor blower filter blocked (HM04); Hoist drive cabinet fan stopped or filter blocked (HD14); Machinery house inlet filters blocked (MV26).

### Hoist gearbox oil and condition check

**How often.** Every 500 running hours.

1. Check the oil level in the sight glass with the gearbox at rest and look at its colour
2. Look for oil at the shaft seals, covers and the drain plug; check the breather is clear
3. Note the oil temperature after a run of work and compare with the last record
4. Listen at each bearing housing and measure vibration; compare with the last record
5. Every 2000 running hours take an oil sample; change the oil every 8000 hours or when the sample says so

**Helps to prevent.** Gearbox oil low or leaking at a seal (GB24); Gearbox oil contaminated or degraded (GB24); Gearbox bearing or gear wear (GB24); Gearbox oil overheating (GB24).

### Coupling inspection

**How often.** Every 1000 running hours.

1. With the hoist locked out, remove the guard of each motor coupling and check the elastic element and the play
2. Read the wear pointer on each drum coupling and record it
3. Check the paint marks on the motor base bolts are unbroken
4. Check the trolley drive coupling in the same way
5. After any motor or gearbox change, measure the alignment before the crane goes back to work

**Helps to prevent.** Hoist motor coupling element worn (CG25); Hoist drum coupling worn to its limit (CG25); Hoist motor and gearbox out of line (CG25); Trolley drive coupling worn (TD15).

<!-- page 72 -->
## Page 72 — Periodic inspections (continued)

### Central lubrication check

**How often.** Weekly.

1. Check the reservoir level and refill through the filler nipple before it reaches the lower mark
2. Start an extra cycle and watch the indicator pin on each distributor move
3. Walk the grease lines and look for leaks, rubbed pipes and heaps of grease
4. Check a fresh grease collar shows at the sheave, wheel and drum bearings

**Helps to prevent.** Grease reservoir empty (LB23); Grease pump not cycling (LB23); Grease line blocked or broken (LB23).

### Trolley brake, wheels, rail and festoon inspection

**How often.** Monthly.

1. Measure the trolley brake friction disc and the air gap
2. Check the stopping distance from full speed against the mark on the girder
3. Walk the trolley rail: joints, clips and wear; measure the wheel flanges with the gauge
4. Check every festoon carrier rolls freely and the loops hang evenly

**Helps to prevent.** Trolley brake lining worn (TD15); Trolley wheel flange wear or rail joint step (TR08); Festoon cable snagged or damaged (TR08).

### Gantry wheels, brakes, rail clamps and storm pins inspection

**How often.** Monthly.

1. Measure the wheel flanges of every bogie with the gauge and look for flat spots
2. After ten minutes of travel compare the brake and bearing temperatures of all bogies
3. Set and release the rail clamps and watch the jaws; check the clamp unit oil level
4. Lower and raise every storm pin, clean the sockets and grease the pins
5. Check the storm pin and clamp signals follow what is seen

**Helps to prevent.** Gantry wheel flange worn or flat-spotted (GD17); Gantry wheel brake dragging (GA09); Rail clamp not released (GA09); Storm pin not raised (GD17); Storm pin limit switch not made (GD17).

<!-- page 73 -->
## Page 73 — Periodic inspections (continued)

### Limit switch function test

**How often.** Every three months.

1. Run the empty hoist slowly into the upper slowdown and stop limits and measure where it stops
2. Run the trolley slowly into the slowdown and stop limits at both ends
3. Raise and lower the boom once and check the up, down and latch signals
4. Compare the hoist height on the screen with the reference mark on the quay
5. Check every limit switch lever, striker and bracket is tight and marked with paint

**Helps to prevent.** Hoist end limit switch stuck or its striker moved (LS31); Trolley end limit switch struck out of place (LS31); Boom up or down limit switch not made (LS31); Boom latch limit switch not made (BM12); Hoist position out of step with the geared limit switch (LS31).

### Load cell and overload test

**How often.** Every six months.

1. Hang the empty spreader free and compare the reading with its marked weight
2. Lift the certified test weight and compare the reading; calibrate if it is more than 1 % out
3. Check the overload trip acts with the test weight plus the overload margin
4. Inspect each load cell cable, plug and gland for crushing and water

**Helps to prevent.** Load cell reading drifting (HL02); Load cell cable or connector damaged (HL02).

### High-voltage equipment, transformer and slip ring inspection

**How often.** Yearly.

1. Have the authorised person isolate, test dead and earth the supply
2. Vacuum the transformer and check its connections for heat marks
3. Check the transformer room fan and its thermostat
4. Open the slip ring housing, measure the brushes and clean the rings
5. Check the high-voltage fuses, their holders and the cable terminations for tracking marks
6. Measure and record the insulation of the trailing cable

**Helps to prevent.** Main transformer overheating (HV18); Transformer room fan stopped (HV18); Cable reel slip rings worn (CR10); One high-voltage phase missing (HV18).

<!-- page 74 -->
## Page 74 — Periodic inspections (continued)

### Control power and electrical room check

**How often.** Every three months.

1. Run the UPS battery test and read the date on the batteries; replace after four years
2. Measure each 24 V supply under load and compare the load current with the rating
3. Clean the air conditioner filter and coil and check the condensate runs away
4. Read the room temperature record for the hottest week

**Helps to prevent.** UPS battery at the end of its life (LV19); 24 V control supply weak or overloaded (LV19); Electrical room air conditioner not cooling (MV26).

### Fire detection and elevator safety test

**How often.** Every six months.

1. Tell the control room, then test every smoke detector with test smoke
2. Switch off the fire panel feeder for one minute and confirm it runs on its batteries
3. Check every elevator landing door lock: the car must not start with a door unlocked
4. Have the authorised elevator technician make the safety gear drop test
5. Enter the results in the fire and elevator logs

**Helps to prevent.** Smoke detector dirty or failed (FD27); Fire panel supply or battery fault (FD27); Elevator landing door lock not made (EL28); Elevator safety gear tripped (EL28).

### Snag protection and trim, list and skew hydraulics check

**How often.** Monthly.

1. Read the accumulator pressure at the start of a shift and after thirty minutes with the pump off
2. Check the gas pre-charge of each accumulator every six months
3. Look for oil at the cylinders, hoses and valve blocks on the backreach
4. Mark the cylinder rods at mid-stroke and look for movement after ten minutes
5. Check all snag cylinders show home

**Helps to prevent.** Snag protection accumulator pressure low (SN30); Trim, list and skew cylinder leaking and drifting (TL29); Snag cylinder not at its home position (SN30).

<!-- page 75 -->
## Page 75 — Periodic inspections (continued)

### Lights and anemometer check

**How often.** Monthly.

1. At dusk count the aviation warning lights from the quay
2. Switch on the floodlights and note any dark or flickering fitting
3. Compare the wind reading with the neighbouring crane's and watch the cups turn

**Helps to prevent.** Aviation warning lamp failed (LT22); Floodlight or its driver failed (LT22); Anemometer not turning (WD11).

<!-- page 76 -->
## Appendix A — Routine checks

| Interval | Check |
|---|---|
| Every shift | Brake action on the first lift; twistlock and landed lights; rope seating by eye; wind reading plausible |
| Weekly | Hoist brake lining thickness and thruster for leaks; spreader hoses and oil level; festoon carriers |
| Monthly | Hoist, trolley and boom ropes along their full length, with attention to the drum crossover zones; rail clamps |
| Six-monthly | Load cell calibration with the test weight; limit switch function tests; slip rings and brushes |

The periodic inspections on the pages before this appendix give the steps for these checks.
Rope discard decisions follow the current rope inspection standard used by the terminal, not this table.

