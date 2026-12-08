# PL-STS40 Ship-to-Shore Container Crane — Maintenance and Troubleshooting Manual

Document SYN-STS40, version 1. **Synthetic.** Written for PortLens from general crane engineering knowledge.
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


- **Drive status screen in the crane monitoring system**: Hoist encoder signal; Trolley position signal; Hoist motor winding temperature; Motor thermistor circuit; Hoist brake supply
- **Load and spreader screen in the crane monitoring system**: Load under the spreader; Load cell signal; Landed signals on the spreader; Twistlock feedback; Telescope position signal; Spreader cable and connector; Spreader hydraulic pressure
- **Safety and interlock screen in the crane monitoring system**: Slack rope switch; Rail clamps; Gantry skew; Boom latch signal; Emergency stop chain; Wind speed; Control network; Remote I/O station power
- **Hoist brake inspection from the machinery house walkway**: Hoist brake thruster; Hoist brake lining thickness
- **Rope, sheave and drum inspection**: Hoist rope condition; Rope seating on sheaves and drum; Spreader level when hanging free; Boom hoist rope; Trolley rope tension
- **Spreader inspection on the ground**: Twistlock movement by eye; Spreader hydraulic oil level; Telescope movement by eye; Spreader valve coil
- **Trolley, festoon and rail inspection**: Festoon cable and carriers; Trolley wheels and rail; Hoist motor blower
- **Gantry, cable reel and quay-level inspection**: Gantry wheel brakes; Anti-collision sensor; Cable reel tension; Cable reel slip rings; Cable guide; Anemometer; Boom latch by eye

<!-- page 5 -->
## Page 5 — HB01 Hoist brake fault

| Possible cause | Part | How often |
|---|---|---|
| Hoist brake thruster not lifting | Hoist brake | occasional |
| Hoist brake limit switch out of adjustment | Hoist brake | common |
| Hoist brake lining worn | Hoist brake | occasional |
| Hoist brake supply missing | Hoist brake | rare |

### Hoist brake thruster not lifting

**Typical signs.** The hoist will not start or stops straight after starting; one brake stays closed while the other opens; oil under the thruster or a hot smell from the brake disc.

**Confirmed by.** Hoist brake thruster in no stroke or leaking or partial stroke

**Procedure: Replace the hoist brake thruster**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Confirm the brake holds the load with the spreader landed
2. Disconnect and remove the thruster
3. Fit the replacement and set the stroke to the mark on the brake arm
4. Test release and closing ten times without load, then with a light container

### Hoist brake limit switch out of adjustment

**Typical signs.** The brake opens and closes normally by eye, but the fault comes and goes, often after a hard stop or after the lining was changed.

**Confirmed by.** Brake eq mismatch

**Procedure: Adjust the hoist brake limit switch**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Watch the brake open and confirm full stroke by eye
2. Reset the switch cam so it changes state at full stroke
3. Tighten and mark the cam
4. Cycle the brake ten times and confirm the signal follows every time

<!-- page 6 -->
## Page 6 — HB01 Hoist brake fault (continued)

### Hoist brake lining worn

**Typical signs.** Longer stopping distance when lowering; the load creeps after stopping; brake wear warning; scoring or blue marks on the disc.

**Confirmed by.** Hoist brake lining thickness lt 5

**Procedure: Replace the hoist brake linings**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Measure both linings and the disc
2. Replace the linings as a pair
3. Bed in with light stops as the brake maker describes
4. Reset the wear switch and record the new thickness

### Hoist brake supply missing

**Typical signs.** Both hoist brakes stay closed; no click from the brake contactor when a hoist command is given; happens suddenly, not gradually.

**Confirmed by.** Hoist brake supply eq absent

**Procedure: Restore the hoist brake supply**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Check the brake supply breaker and fuse
2. Check the brake contactor pulls in on command
3. Replace the failed part
4. Test release without load

<!-- page 7 -->
## Page 7 — HL02 Hoist overload

| Possible cause | Part | How often |
|---|---|---|
| Container heavier than the rated load | Hoist load path | common |
| Load cell reading drifting | Load cell | occasional |
| Load cell cable or connector damaged | Load cell | occasional |

### Container heavier than the rated load

**Typical signs.** Trips as the container leaves the ground or the ship; the same container trips every time; other containers lift normally.

**Confirmed by.** Load under the spreader gt 65

**Procedure: Set the overweight container aside**

Before you start: Spreader landed and ropes slack.

1. Land the container
2. Report the measured weight to the control room
3. Do not lift it again with this crane mode
4. Continue with the next container and confirm normal readings

### Load cell reading drifting

**Typical signs.** The empty spreader does not read close to its own weight; the reading changes with temperature or after rain; overload trips on containers known to be light.

**Confirmed by.** Load cell signal eq drifting

**Procedure: Recalibrate the load cells**

Before you start: Work permit issued; Wind below the working limit.

1. Hang the empty spreader free and note each load cell
2. Zero and calibrate with the test weight
3. Replace a cell that will not hold calibration
4. Lift a container of known weight to confirm

<!-- page 8 -->
## Page 8 — HL02 Hoist overload (continued)

### Load cell cable or connector damaged

**Typical signs.** The load reading drops to nothing or jumps to full scale; worse when the trolley moves; one corner reads nothing.

**Confirmed by.** Load cell signal eq no signal

**Procedure: Repair the load cell cable**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Fall protection worn and anchored.

1. Find the corner with no signal
2. Inspect the cable and plug for crushing and water
3. Replace the cable or plug
4. Check zero and lift a container of known weight

<!-- page 9 -->
## Page 9 — HS03 Hoist speed feedback fault

| Possible cause | Part | How often |
|---|---|---|
| Hoist encoder coupling loose | Hoist encoder | occasional |
| Hoist encoder cable or supply failed | Hoist encoder | rare |

### Hoist encoder coupling loose

**Typical signs.** The hoist jerks or hunts at steady speed; trips more often when lowering fast; a ticking sound from the motor non-drive end.

**Confirmed by.** Hoist encoder signal eq jumping

**Procedure: Re-fit the hoist encoder coupling**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Remove the encoder cover
2. Check the coupling and its grub screws
3. Replace a worn coupling and tighten to the mark
4. Run the hoist slowly up and down and confirm a steady speed reading

### Hoist encoder cable or supply failed

**Typical signs.** The hoist will not move at all and trips at once on a command; started after rain, washing or work in the machinery house.

**Confirmed by.** Hoist encoder signal eq no signal

**Procedure: Repair the hoist encoder connection**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Check the encoder plug for water and bent pins
2. Check the supply at the drive terminal
3. Replace the cable or the encoder
4. Run the hoist slowly and confirm the speed reading

<!-- page 10 -->
## Page 10 — HM04 Hoist motor overtemperature

| Possible cause | Part | How often |
|---|---|---|
| Hoist motor blower not running | Hoist motor | occasional |
| Hoist motor blower filter blocked | Hoist motor | common |
| Hoist motor thermistor circuit open | Hoist motor | rare |
| Hoist worked beyond its duty cycle | Hoist motor | occasional |

### Hoist motor blower not running

**Typical signs.** The motor is hot to stand near; no air from the blower outlet; trips after a run of heavy lifts and clears after a wait.

**Confirmed by.** Hoist motor blower eq stopped

**Procedure: Restore the hoist motor blower**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Check the blower breaker and overload
2. Check the blower turns freely by hand
3. Replace the blower motor if seized
4. Run the hoist and confirm the winding temperature falls

### Hoist motor blower filter blocked

**Typical signs.** The blower runs but little air comes out; dust or salt crust on the inlet; trips on hot afternoons.

**Confirmed by.** Hoist motor blower eq weak airflow

**Procedure: Clean the hoist motor blower filter**

Before you start: Work permit issued; Crane isolated, locked out and tagged.

1. Remove the inlet filter
2. Clean or replace it
3. Clear the air path of dust
4. Run the hoist and confirm the winding temperature falls

<!-- page 11 -->
## Page 11 — HM04 Hoist motor overtemperature (continued)

### Hoist motor thermistor circuit open

**Typical signs.** The fault appears with a cold motor, even at the start of a shift; the temperature reading is fixed or impossible.

**Confirmed by.** Motor thermistor circuit in open circuit or short circuit

**Procedure: Repair the hoist motor thermistor circuit**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Measure the thermistor at the motor terminal box
2. Check the cable to the drive
3. Repair the cable or switch to the spare thermistor
4. Confirm a plausible temperature reading

### Hoist worked beyond its duty cycle

**Typical signs.** A long run of heavy containers without pause; the blower is running and clean; temperature falls normally when the crane rests.

**Confirmed by.** Hoist motor winding temperature gt 120

**Procedure: Let the hoist motor cool and review the work plan**

Before you start: Spreader landed and ropes slack.

1. Park the spreader and let the blower run
2. Wait until the winding temperature is back in the normal range
3. Tell the control room about the heavy sequence
4. Resume and watch the temperature

<!-- page 12 -->
## Page 12 — RP05 Hoist rope fault

| Possible cause | Part | How often |
|---|---|---|
| Rope went slack on landing | Hoist rope | common |
| Rope out of its sheave groove or crossed on the drum | Hoist rope | rare |
| Hoist rope past its discard limit | Hoist rope | occasional |
| Hoist ropes unequal in length | Hoist rope | occasional |

### Rope went slack on landing

**Typical signs.** Happens when landing on a container or the quay; the ropes hang loose for a moment; nothing looks damaged.

**Confirmed by.** Slack rope switch eq tripped

**Procedure: Reset after a slack rope trip**

Before you start: Wind below the working limit.

1. Raise slowly until all four ropes carry load
2. Walk the rope path and confirm every rope is in its groove
3. Reset the trip
4. Make one slow lift and landing to confirm

### Rope out of its sheave groove or crossed on the drum

**Typical signs.** A scraping or banging sound from the trolley or the drum; the spreader hangs unevenly; often follows a slack rope event.

**Confirmed by.** Rope seating on sheaves and drum in off groove or crossed on drum

**Procedure: Re-seat the hoist rope**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack; Fall protection worn and anchored.

1. Stop all hoist motion
2. Take the load off the rope with the spreader landed
3. Guide the rope back into the groove with the proper tools
4. Inspect the rope where it ran off and discard it if damaged
5. Run the full hoist path slowly

<!-- page 13 -->
## Page 13 — RP05 Hoist rope fault (continued)

### Hoist rope past its discard limit

**Typical signs.** Broken wires that catch a rag; a kink or flat spot; rust between strands; a rope that has lost diameter near the drum crossover.

**Confirmed by.** Hoist rope condition in broken wires or kinked or corroded

**Procedure: Replace the hoist rope**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack; Fall protection worn and anchored.

1. Take the crane out of service
2. Measure and record the damage against the discard criteria in the rope standard
3. Replace the rope with the specified construction and length
4. Check the rope ends and clamps
5. Run in the new rope with light loads

### Hoist ropes unequal in length

**Typical signs.** The empty spreader hangs tilted; twistlocks reach one end of the container first; worse after a new rope was fitted.

**Confirmed by.** Spreader level when hanging free eq tilted

**Procedure: Level the spreader by rope adjustment**

Before you start: Work permit issued; Wind below the working limit; Fall protection worn and anchored.

1. Hang the empty spreader free in calm wind
2. Measure the height of each corner
3. Adjust the rope anchors or trim cylinders
4. Repeat until the corners are level

<!-- page 14 -->
## Page 14 — SP06 Twistlock fault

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

**Confirmed by.** Landed signals on the spreader in partial or none

**Procedure: Free the landing pin and reset its sensor**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Find the corner without a landed signal
2. Clean the pin and check it moves freely
3. Set the sensor gap and tighten it
4. Land on a container and confirm all four signals

### Twistlock position sensor out of place

**Typical signs.** All four locks turn by eye, but one lock light disagrees; the fault follows knocks on the spreader corner.

**Confirmed by.** Twistlock feedback eq one differs

**Procedure: Reset the twistlock position sensor**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Find the corner whose signal disagrees
2. Check the sensor bracket and target
3. Set the gap and lock the bracket
4. Lock and unlock ten times on a container and confirm the signals

<!-- page 15 -->
## Page 15 — SP06 Twistlock fault (continued)

### Twistlock mechanically jammed

**Typical signs.** One lock turns slowly or not at all; grinding at one corner; damage or a bent lock after a hard landing.

**Confirmed by.** Twistlock movement by eye in stiff or jammed

**Procedure: Replace the jammed twistlock**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Never force or cut a lock under load
2. Land the spreader on stands
3. Remove the twistlock and its linkage
4. Fit a replacement of the same hand and grease it
5. Lock and unlock ten times and confirm the signals

### Spreader hydraulic pressure low

**Typical signs.** All spreader functions are slow, not just the locks; the pump sounds strained or runs all the time; worse when cold.

**Confirmed by.** Spreader hydraulic pressure lt 110

**Procedure: Restore spreader hydraulic pressure**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Check the pump runs and its coupling is sound
2. Check the relief valve setting against the plate
3. Replace the pump or reset the relief valve
4. Confirm pressure and cycle every spreader function

<!-- page 16 -->
## Page 16 — SP06 Twistlock fault (continued)

### Spreader hydraulic oil low or leaking

**Typical signs.** Oil on the container roof or the quay; functions fade during the shift; the pump sounds like it is sucking air.

**Confirmed by.** Spreader hydraulic oil level eq low

**Procedure: Find the leak and refill the spreader hydraulic oil**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Find the leaking hose, fitting or cylinder
2. Replace it and clean up the spilled oil
3. Refill with the specified oil to the mark
4. Bleed and cycle every spreader function

### Spreader cable or connector fault

**Typical signs.** Several spreader signals drop together; the fault comes and goes with trolley travel or hoisting; the connector is wet or its latch is loose.

**Confirmed by.** Spreader cable and connector in intermittent or lost

**Procedure: Repair the spreader cable connection**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Inspect the spreader plug and socket for water and burnt pins
2. Inspect the cable where it enters the basket
3. Dry, repair or replace the plug or cable
4. Confirm all spreader signals with the spreader hanging and landed

<!-- page 17 -->
## Page 17 — ST07 Spreader telescope fault

| Possible cause | Part | How often |
|---|---|---|
| Telescope position sensor not seen | Spreader telescope | common |
| Telescope beams binding on worn slide pads | Spreader telescope | occasional |
| Spreader valve coil not responding | Spreader hydraulic unit | rare |

### Telescope position sensor not seen

**Typical signs.** The beams reach the stop by eye, but the size light does not come on; the crane refuses to lock.

**Confirmed by.** Telescope position signal in between positions or missing

**Procedure: Reset the telescope position sensor**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Extend to the position that is not seen
2. Check the sensor and its target plate
3. Set the gap and lock the bracket
4. Change size three times and confirm each position signal

### Telescope beams binding on worn slide pads

**Typical signs.** The beams move in jerks or one side lags; squealing while telescoping; shiny wear marks on the beams.

**Confirmed by.** Telescope movement by eye in jerky or stuck

**Procedure: Replace the telescope slide pads**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Support the spreader on stands
2. Measure the slide pad clearance
3. Replace worn pads and shim to the clearance on the plate
4. Grease and change size three times

<!-- page 18 -->
## Page 18 — ST07 Spreader telescope fault (continued)

### Spreader valve coil not responding

**Typical signs.** One function is dead while the others work; no click at the valve block on command.

**Confirmed by.** Spreader valve coil eq no response

**Procedure: Replace the spreader valve coil**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Identify the valve for the dead function
2. Check the plug and measure the coil
3. Replace the coil or the plug
4. Operate the function ten times

<!-- page 19 -->
## Page 19 — TR08 Trolley travel fault

| Possible cause | Part | How often |
|---|---|---|
| Trolley rope tension lost | Trolley rope | occasional |
| Trolley position signal unstable | Trolley encoder | occasional |
| Festoon cable snagged or damaged | Festoon | occasional |
| Trolley wheel flange wear or rail joint step | Trolley wheels | rare |

### Trolley rope tension lost

**Typical signs.** The trolley starts with a jolt or overshoots; the rope sags on the boom; the tensioner is at the end of its travel.

**Confirmed by.** Trolley rope tension eq slack

**Procedure: Re-tension the trolley rope**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Boom down and latched, trolley parked; Fall protection worn and anchored.

1. Park the trolley at the tensioning position
2. Tension to the mark on the tensioner
3. Inspect the rope ends and the tensioner cylinder
4. Travel the full length slowly both ways

### Trolley position signal unstable

**Typical signs.** The trolley stops short or over the wrong lane; the position on the screen jumps; slowdown comes too early or too late.

**Confirmed by.** Trolley position signal in jumping or no signal

**Procedure: Repair the trolley position feedback**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Boom down and latched, trolley parked.

1. Check the encoder wheel or coupling for slip
2. Check the cable and plug
3. Replace the faulty part
4. Re-reference the position and travel the full length

<!-- page 20 -->
## Page 20 — TR08 Trolley travel fault (continued)

### Festoon cable snagged or damaged

**Typical signs.** A carrier is stuck or off its track; loops hang unevenly; trips come at the same trolley position.

**Confirmed by.** Festoon cable and carriers in snagged or damaged

**Procedure: Free and repair the festoon**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Boom down and latched, trolley parked; Fall protection worn and anchored.

1. Stop trolley travel
2. Free the stuck carrier and check its wheels
3. Replace damaged cable or carriers
4. Travel the full length slowly and watch the loops

### Trolley wheel flange wear or rail joint step

**Typical signs.** A bang or a knock at the same place on every pass; metal dust on the rail; the trolley crabs to one side.

**Confirmed by.** Trolley wheels and rail in flange wear or rail joint step

**Procedure: Correct the trolley rail joint or replace the wheel**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Boom down and latched, trolley parked; Fall protection worn and anchored.

1. Mark the place where the knock occurs
2. Measure the rail joint step and the wheel flange
3. Grind or shim the joint, or replace the wheel
4. Travel the full length and listen

<!-- page 21 -->
## Page 21 — GA09 Gantry travel fault

| Possible cause | Part | How often |
|---|---|---|
| Gantry legs out of step | Gantry drive | occasional |
| Rail clamp not released | Rail clamp | common |
| Gantry wheel brake dragging | Gantry brake | occasional |
| Anti-collision sensor dirty or out of line | Anti-collision sensor | common |

### Gantry legs out of step

**Typical signs.** One side arrives before the other; wheel flanges squeal on the rail; trips after a long travel.

**Confirmed by.** Gantry skew eq skewed

**Procedure: Square the gantry and check the drives**

Before you start: Work permit issued; Wind below the working limit.

1. Travel slowly to the squaring marks
2. Square the crane with the skew correction mode
3. Compare motor currents left and right
4. Inspect the lagging side's brakes and drives

### Rail clamp not released

**Typical signs.** The gantry will not start; one clamp is still on the rail by eye; common after high wind or a power dip.

**Confirmed by.** Rail clamps in clamped or mismatch

**Procedure: Release and check the rail clamp**

Before you start: Work permit issued; Wind below the working limit.

1. Check the clamp hydraulic unit and its oil
2. Release the clamp and watch the jaws clear the rail
3. Reset the clamp limit switch if the jaws are clear
4. Travel a short distance each way

<!-- page 22 -->
## Page 22 — GA09 Gantry travel fault (continued)

### Gantry wheel brake dragging

**Typical signs.** One bogie is hot or smells; the crane pulls to one side; high current on one gantry drive.

**Confirmed by.** Gantry wheel brakes eq dragging

**Procedure: Free the dragging gantry brake**

Before you start: Work permit issued; Crane isolated, locked out and tagged.

1. Find the hot bogie
2. Check the brake air gap and release
3. Adjust or replace the brake
4. Travel and compare temperatures after ten minutes

### Anti-collision sensor dirty or out of line

**Typical signs.** The gantry slows or stops with nothing in the way; worse in rain, fog or low sun; fine after the lens is wiped.

**Confirmed by.** Anti-collision sensor in dirty or misaligned

**Procedure: Clean and align the anti-collision sensor**

Before you start: Work permit issued.

1. Clean the lens with a soft cloth
2. Check the bracket for knocks
3. Align to the target on the neighbouring crane
4. Approach the neighbour slowly and confirm the slowdown and stop distances

<!-- page 23 -->
## Page 23 — CR10 Cable reel fault

| Possible cause | Part | How often |
|---|---|---|
| Cable reel tension wrong | Cable reel | occasional |
| Cable reel slip rings worn | Cable reel slip ring | rare |
| Cable guide jammed | Cable guide | occasional |

### Cable reel tension wrong

**Typical signs.** Cable lies loose on the quay or is pulled tight at the guide; the reel lags or races when the gantry changes direction.

**Confirmed by.** Cable reel tension in slack or over tension

**Procedure: Reset the cable reel tension**

Before you start: Work permit issued; Crane isolated, locked out and tagged.

1. Check the reel drive and its torque setting
2. Check the dancer or tension arm moves freely
3. Set the tension to the mark
4. Travel both ways past the feed point and watch the cable

### Cable reel slip rings worn

**Typical signs.** Brief power or signal drops while the gantry travels; a burnt smell or black dust in the slip ring housing.

**Confirmed by.** Cable reel slip rings in worn or arcing marks

**Procedure: Service the cable reel slip rings**

Before you start: Work permit issued; Quay feeder isolated, earthed and locked out; Fall protection worn and anchored.

1. Open the housing only after isolation at the quay feed
2. Inspect rings and brushes
3. Replace brushes and clean or replace rings
4. Travel both ways and watch the supply voltage

<!-- page 24 -->
## Page 24 — CR10 Cable reel fault (continued)

### Cable guide jammed

**Typical signs.** The cable rubs or climbs out of the guide; debris in the cable slot; the guide rollers do not turn.

**Confirmed by.** Cable guide eq jammed

**Procedure: Free the cable guide**

Before you start: Work permit issued; Crane isolated, locked out and tagged.

1. Stop gantry travel
2. Clear the slot and the rollers
3. Replace seized rollers
4. Travel both ways past the feed point

<!-- page 25 -->
## Page 25 — WD11 Wind alarm

| Possible cause | Part | How often |
|---|---|---|
| Wind above the working limit | Site conditions | common |
| Anemometer not turning | Anemometer | occasional |
| Anemometer signal lost | Anemometer | rare |

### Wind above the working limit

**Typical signs.** Gusts can be felt and seen; neighbouring cranes alarm at the same time; the spreader swings without trolley motion.

**Confirmed by.** Wind speed gt 20

**Procedure: Secure the crane for wind**

Before you start: no special precondition.

1. Land the container and raise the spreader
2. Park at the tie-down position
3. Set rail clamps, storm pins and tie-downs
4. Wait for the control room to clear work

### Anemometer not turning

**Typical signs.** The wind reading stays the same for minutes; the cups are still while flags are moving; ice, salt or a worn bearing.

**Confirmed by.** Anemometer eq frozen

**Procedure: Replace the anemometer**

Before you start: Work permit issued; Fall protection worn and anchored; Wind below the working limit.

1. Compare with the neighbouring crane's reading
2. Work under the site rule for a missing wind reading
3. Replace the anemometer head
4. Confirm the reading follows the neighbour's

<!-- page 26 -->
## Page 26 — WD11 Wind alarm (continued)

### Anemometer signal lost

**Typical signs.** The reading shows nothing or a fixed alarm value; started after lightning, rain or work on the boom tip.

**Confirmed by.** Anemometer eq no signal

**Procedure: Repair the anemometer signal**

Before you start: Work permit issued; Fall protection worn and anchored; Wind below the working limit.

1. Check the junction box for water
2. Check the cable along the boom
3. Repair the cable or replace the transmitter
4. Confirm the reading follows the neighbour's

<!-- page 27 -->
## Page 27 — BM12 Boom latch fault

| Possible cause | Part | How often |
|---|---|---|
| Boom latch limit switch not made | Boom latch | common |
| Boom latch not fully engaged | Boom latch | rare |
| Boom hoist rope slack | Boom hoist rope | occasional |

### Boom latch limit switch not made

**Typical signs.** The latch is fully in by eye but the crane will not allow trolley travel; the fault follows boom raising and lowering.

**Confirmed by.** Boom latch signal eq mismatch

**Procedure: Adjust the boom latch limit switch**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Fall protection worn and anchored.

1. Confirm the latch is fully engaged by eye
2. Reset the switch so it is made with the latch home
3. Lock the adjustment
4. Raise and lower the boom once and confirm the signal

### Boom latch not fully engaged

**Typical signs.** The latch hook has not dropped over the pin; the boom moved in wind; dirt or lack of grease on the latch.

**Confirmed by.** Boom latch by eye eq not engaged

**Procedure: Engage and service the boom latch**

Before you start: Work permit issued; Fall protection worn and anchored; Wind below the working limit.

1. Keep the trolley off the boom
2. Raise the boom slightly and lower it onto the latch
3. Clean and grease the latch
4. Confirm full engagement by eye and by signal

<!-- page 28 -->
## Page 28 — BM12 Boom latch fault (continued)

### Boom hoist rope slack

**Typical signs.** Loose turns on the boom hoist drum; the rope hangs in a belly with the boom down.

**Confirmed by.** Boom hoist rope eq slack

**Procedure: Take up the boom hoist rope**

Before you start: Work permit issued; Fall protection worn and anchored; Wind below the working limit.

1. With the boom latched, check the drum for loose turns
2. Take up the slack under control
3. Inspect the rope where it lay loose
4. Raise and lower the boom once

<!-- page 29 -->
## Page 29 — CM13 Control and safety chain fault

| Possible cause | Part | How often |
|---|---|---|
| Control network connector loose | Control network | common |
| Remote I/O station without power | Remote I/O station | occasional |
| Emergency stop pressed or its chain open | Emergency stop chain | common |

### Control network connector loose

**Typical signs.** Several unrelated faults appear and clear together; worse when the trolley or boom moves; a station blinks on the network screen.

**Confirmed by.** Control network eq intermittent

**Procedure: Re-seat the control network connector**

Before you start: Work permit issued; Crane isolated, locked out and tagged.

1. Find the station that drops out
2. Check its plug, shield clamp and terminator
3. Replace a damaged plug or cable
4. Watch the network screen through a full work cycle

### Remote I/O station without power

**Typical signs.** A whole group of signals is missing at once, for example everything on the trolley; no lights on the station.

**Confirmed by.** Remote I/O station power eq off

**Procedure: Restore the remote I/O station supply**

Before you start: Work permit issued; Crane isolated, locked out and tagged.

1. Check the station breaker and supply unit
2. Check for water in the cabinet
3. Replace the failed supply unit
4. Confirm all signals of that station

<!-- page 30 -->
## Page 30 — CM13 Control and safety chain fault (continued)

### Emergency stop pressed or its chain open

**Typical signs.** Nothing moves and control power will not come on; someone pressed a stop button, or a cable was pulled.

**Confirmed by.** Emergency stop chain eq open

**Procedure: Find and reset the open emergency stop**

Before you start: no special precondition.

1. Ask on the radio who pressed a stop and why
2. Find the open point on the safety screen
3. Remove the reason for the stop before resetting
4. Reset and test the button that was used

<!-- page 31 -->
## Appendix A — Routine checks

| Interval | Check |
|---|---|
| Every shift | Brake action on the first lift; twistlock and landed lights; rope seating by eye; wind reading plausible |
| Weekly | Hoist brake lining thickness and thruster for leaks; spreader hoses and oil level; festoon carriers |
| Monthly | Hoist, trolley and boom ropes along their full length, with attention to the drum crossover zones; rail clamps |
| Six-monthly | Load cell calibration with the test weight; limit switch function tests; slip rings and brushes |

Rope discard decisions follow the current rope inspection standard used by the terminal, not this table.

