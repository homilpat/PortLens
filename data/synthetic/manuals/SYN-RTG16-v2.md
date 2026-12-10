# PL-RTG16 Rubber-Tyred Gantry Yard Crane — Maintenance and Troubleshooting Manual

Document SYN-RTG16, version 2. **Synthetic.** Written for PortLens from general crane engineering knowledge.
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


- **Engine, battery and DC bus screen in the yard crane monitoring system**: Fuel tank level; Engine start battery voltage; Battery module balance; Battery pack main contactor; DC bus pre-charge; Braking resistor; How much the engine runs
- **Gantry travel and steering screen in the yard crane monitoring system**: Wheel turning position signal; Wheel turning hydraulic pressure; Lane guide signal; Gantry wheel encoder signal; Sway angle sensor; Gantry travel after a wheel turn
- **Position and stacking screen in the yard crane monitoring system**: Trolley row position switch; Gantry bay position against the yard marks; Hoist height reference; Hoist speed against the lever
- **Engine room and electrical room inspection with the engine stopped**: Fuel filter and water bowl; Engine radiator and coolant; Battery pack cooling; Drive cabinet cooling
- **Wheel, tyre and turning gear inspection at ground level**: Lowest tyre pressure; Tyre condition; Wheel drive chain; Wheel turning lock pin; Lane guide sensor
- **Trolley, hoist and anti-sway inspection from the trolley platform**: Hoist brake release; Trolley cable chain; Anti-sway rope; Anti-sway damper; Stack height laser distance sensor; Landing sensor bracket and pin by eye
- **Operator's account and the fault history list**: When the fault or warning comes; What happened before the fault first appeared; How the trouble has developed; Engine under a heavy lift; How the crane tracks when travelling; How the gantry moves; Spreader swing after the trolley stops

<!-- page 5 -->
## Page 5 — EG01 Engine generator set fault

| Possible cause | Part | How often |
|---|---|---|
| Fuel tank nearly empty | Fuel system | common |
| Fuel filter clogged or water in the bowl | Fuel system | occasional |
| Engine start battery weak | Engine start battery | occasional |
| Radiator fins blocked or coolant low | Engine cooling | occasional |

### Fuel tank nearly empty

**Typical signs.** The engine loses power under a heavy lift; it surges and then stops; it restarts and runs for a short time only; the refuelling round was missed or the crane worked a long shift.

**Evidence.** Fuel tank level lt 15; Engine under a heavy lift eq loses power (also seen with other causes)

**Procedure: Refuel and bleed the fuel system**

Before you start: Engine stopped and start battery isolated; Crane parked clear of the truck lane with wheels chocked.

1. Park the crane at the refuelling point and stop the engine
2. Fill the tank and check the tank cap seal
3. Bleed the fuel line with the hand pump until no air comes out
4. Start the engine and run it without load for five minutes

### Fuel filter clogged or water in the bowl

**Typical signs.** The engine loses power under a heavy lift; it idles normally; there is plenty of fuel in the tank; water or dark sludge can be seen in the filter bowl.

**Evidence.** Fuel filter and water bowl in clogged or water in bowl; Engine under a heavy lift eq loses power (also seen with other causes); What happened before the fault first appeared eq rain or washing (also seen with other causes)

**Procedure: Drain the water bowl and replace the fuel filter**

Before you start: Work permit issued; Engine stopped and start battery isolated; Crane parked clear of the truck lane with wheels chocked.

1. Drain the water bowl into a container
2. Replace the filter element and its seal
3. Bleed the fuel line with the hand pump
4. Run the engine and hoist a heavy container to confirm full power

<!-- page 6 -->
## Page 6 — EG01 Engine generator set fault (continued)

### Engine start battery weak

**Typical signs.** The starter turns slowly or only clicks; the cab lights dim when the start key is turned; it is worst on a cold morning; the crane stood unused for some days.

**Evidence.** Engine start battery voltage lt 24; When the fault or warning comes eq cold morning (also seen with other causes)

**Procedure: Charge or replace the engine start batteries**

Before you start: Work permit issued; Crane parked clear of the truck lane with wheels chocked.

1. Clean and tighten the battery terminals
2. Measure each battery after a rest of ten minutes
3. Charge the pair, or replace both if one will not hold charge
4. Start the engine three times in a row and check the charging voltage

### Radiator fins blocked or coolant low

**Typical signs.** An engine temperature warning; it comes on hot days or after a long run of work; dust and paper are packed into the radiator face; a sweet smell or a wet patch under the engine.

**Evidence.** Engine radiator and coolant in fins blocked or coolant low

**Procedure: Clean the radiator and restore the coolant level**

Before you start: Work permit issued; Engine stopped and start battery isolated; Crane parked clear of the truck lane with wheels chocked.

1. Let the engine cool before opening the coolant cap
2. Blow the radiator fins clean from the fan side
3. Find and repair any coolant leak, then top up to the mark
4. Run the engine under load and watch the temperature settle

<!-- page 7 -->
## Page 7 — BP02 Hybrid battery pack fault

| Possible cause | Part | How often |
|---|---|---|
| Battery pack cooling fan stopped or filter blocked | Battery pack | common |
| One battery module lower than the others | Battery pack | occasional |
| Battery pack main contactor not closing | Battery pack contactor | rare |

### Battery pack cooling fan stopped or filter blocked

**Typical signs.** A pack temperature warning; it comes on hot days or after a long run of work; the crane limits hoist speed by itself; no air moves at the battery room outlet or the inlet filter is grey with dust.

**Evidence.** Battery pack cooling in fan stopped or filter blocked; Hoist speed against the lever eq held slow by the crane (also seen with other causes); When the fault or warning comes eq hot days or long work (also seen with other causes)

**Procedure: Restore battery pack cooling**

Before you start: Work permit issued; Battery pack isolated and DC bus discharged.

1. Check the cooling fan breaker and that the fan turns freely
2. Clean or replace the inlet filter
3. Replace a seized fan
4. Run the crane and confirm the pack temperature falls

### One battery module lower than the others

**Typical signs.** The pack shows full but empties quickly; the engine runs far more than it used to; the same module is always the lowest on the screen; it has grown worse slowly over days or weeks.

**Evidence.** Battery module balance eq one module low; How much the engine runs eq far more than before (also seen with other causes); How the trouble has developed eq grew slowly (also seen with other causes)

**Procedure: Balance or replace the low battery module**

Before you start: Work permit issued; Battery pack isolated and DC bus discharged.

1. Note which module reads low and by how much
2. Run the balancing charge and compare again
3. Replace the module if it is still low after balancing
4. Work ten lifts and confirm the modules stay together

<!-- page 8 -->
## Page 8 — BP02 Hybrid battery pack fault (continued)

### Battery pack main contactor not closing

**Typical signs.** The engine runs far more than it used to; fuel use is high; no clunk from the battery room at start-up, or a rattling sound; lowering a container no longer charges the pack.

**Evidence.** Battery pack main contactor in stays open or chattering; How much the engine runs eq far more than before (also seen with other causes)

**Procedure: Repair the battery pack main contactor circuit**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Battery pack isolated and DC bus discharged.

1. Check the contactor control fuse and the coil supply
2. Inspect the contactor tips for burning
3. Replace the contactor or the failed fuse
4. Start up and confirm the pack charges while lowering

<!-- page 9 -->
## Page 9 — DB03 DC bus and drive fault

| Possible cause | Part | How often |
|---|---|---|
| DC bus pre-charge not completing | DC bus | occasional |
| Braking resistor open or overheated | Braking resistor | occasional |
| Drive cabinet fan stopped or filter blocked | Drive cabinet | common |

### DC bus pre-charge not completing

**Typical signs.** The drives never become ready after start-up; the fault comes at once, before any motion; often after the crane was switched off and on again quickly.

**Evidence.** DC bus pre-charge eq times out; What happened before the fault first appeared eq power cut or quick restart (also seen with other causes)

**Procedure: Repair the DC bus pre-charge circuit**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Battery pack isolated and DC bus discharged.

1. Wait the discharge time on the cabinet label and prove the bus dead
2. Check the pre-charge resistor and its fuse
3. Check that the pre-charge contactor pulls in
4. Replace the failed part and start up three times

### Braking resistor open or overheated

**Typical signs.** The trip comes while lowering a heavy container or stopping the gantry; hot air or a burnt smell from the resistor bank on the roof; hoisting works normally.

**Evidence.** Braking resistor in open circuit or overheated

**Procedure: Replace the failed braking resistor element**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Battery pack isolated and DC bus discharged; Fall protection worn and anchored.

1. Let the resistor bank cool
2. Measure each element and find the open one
3. Replace the element and clean the air path through the bank
4. Lower a heavy container at full speed and confirm no trip

<!-- page 10 -->
## Page 10 — DB03 DC bus and drive fault (continued)

### Drive cabinet fan stopped or filter blocked

**Typical signs.** Drive trips that clear after a rest; it comes on hot days or after a long run of work; the electrical room is hot to walk into; the cabinet filter mat is dark with dust.

**Evidence.** Drive cabinet cooling in fan stopped or filter blocked; When the fault or warning comes eq hot days or long work (also seen with other causes)

**Procedure: Restore drive cabinet cooling**

Before you start: Work permit issued; Crane isolated, locked out and tagged.

1. Replace the cabinet filter mats
2. Check each cabinet fan runs and replace a stopped one
3. Check the electrical room air conditioner is cooling
4. Work for an hour and confirm the drive temperature stays normal

<!-- page 11 -->
## Page 11 — GW04 Gantry wheel drive fault

| Possible cause | Part | How often |
|---|---|---|
| Tyre pressure low | Tyres | common |
| Tyre cut, bulged or unevenly worn | Tyres | occasional |
| Wheel drive chain slack or worn | Wheel drive | occasional |

### Tyre pressure low

**Typical signs.** One corner sits lower and the tyre bulges at the ground; the crane pulls to that side when travelling; the gantry motor on that side draws more current.

**Evidence.** Lowest tyre pressure lt 900; How the crane tracks when travelling eq off to one side (also seen with other causes)

**Procedure: Inflate the tyre and find the leak**

Before you start: Work permit issued; Crane parked clear of the truck lane with wheels chocked; Spreader landed and ropes slack.

1. Stand to the side of the tyre, never in front of the rim
2. Inflate inside the safety cage or with a clip-on chuck and a long hose
3. Check the valve and the rim seat with soapy water
4. Measure the pressure again after one hour

### Tyre cut, bulged or unevenly worn

**Typical signs.** A thump once per wheel turn; cord showing in a cut or a lump on the side wall; one tyre worn smooth on one edge.

**Evidence.** Tyre condition in cut or bulge or uneven wear

**Procedure: Replace the damaged tyre**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Crane parked clear of the truck lane with wheels chocked; Spreader landed and ropes slack.

1. Take the crane out of service and keep people away from the tyre
2. Deflate the tyre fully before loosening any wheel nut
3. Jack and support the corner on rated stands
4. Fit the replacement wheel and tighten the nuts in the cross pattern
5. Inflate to the pressure on the plate and check the nuts again after the first shift

<!-- page 12 -->
## Page 12 — GW04 Gantry wheel drive fault (continued)

### Wheel drive chain slack or worn

**Typical signs.** A clatter from one wheel corner when the gantry starts or reverses; the chain hangs in a belly or looks dry and red; the gantry moves in jerks.

**Evidence.** Wheel drive chain in slack or dry or worn; How the gantry moves eq jerks (also seen with other causes)

**Procedure: Tension and lubricate the wheel drive chain**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Crane parked clear of the truck lane with wheels chocked.

1. Remove the chain guard
2. Measure the chain sag and the wear against the marks
3. Replace a chain past the wear mark, otherwise set the tension
4. Lubricate and refit the guard
5. Travel both ways and listen at that corner

<!-- page 13 -->
## Page 13 — WT05 Wheel turning fault

| Possible cause | Part | How often |
|---|---|---|
| Wheel turning position sensor not seen | Wheel turning gear | common |
| Wheel turning hydraulic pressure low | Wheel turning hydraulic unit | occasional |
| Wheel turning lock pin not engaged | Wheel turning lock pin | occasional |

### Wheel turning position sensor not seen

**Typical signs.** All wheels have turned fully by eye, but the screen does not show the new direction; gantry travel stays blocked after the turn; mud or a bent bracket at one corner.

**Evidence.** Wheel turning position signal in between positions or missing; Gantry travel after a wheel turn eq refused (also seen with other causes)

**Procedure: Reset the wheel turning position sensor**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Crane parked clear of the truck lane with wheels chocked.

1. Find the corner whose position is not seen
2. Clean the sensor and its target
3. Set the gap and lock the bracket
4. Turn the wheels to both positions three times and confirm the signals

### Wheel turning hydraulic pressure low

**Typical signs.** The wheels turn slowly or stop part way; the turning pump whines; oil on the ground under a turning cylinder or a low level in the tank sight glass; it has grown worse slowly over days or weeks.

**Evidence.** Wheel turning hydraulic pressure lt 140; Gantry travel after a wheel turn eq refused (also seen with other causes); How the trouble has developed eq grew slowly (also seen with other causes)

**Procedure: Restore wheel turning hydraulic pressure**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Crane parked clear of the truck lane with wheels chocked.

1. Check the oil level and look for leaking hoses and cylinders
2. Repair the leak and refill to the mark
3. Check the pump and the relief valve setting against the plate
4. Turn the wheels to both positions and confirm the pressure holds

<!-- page 14 -->
## Page 14 — WT05 Wheel turning fault (continued)

### Wheel turning lock pin not engaged

**Typical signs.** The wheels reach the new position but one pin stays out; the pin is rusty or packed with dirt; gantry travel stays blocked after the turn.

**Evidence.** Wheel turning lock pin in not engaged or stuck; Gantry travel after a wheel turn eq refused (also seen with other causes)

**Procedure: Free and grease the wheel turning lock pin**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Crane parked clear of the truck lane with wheels chocked.

1. Find the corner whose pin is out
2. Clean the pin and its hole and remove burrs
3. Grease the pin and check its cylinder or spring
4. Turn the wheels both ways and confirm every pin drops in

<!-- page 15 -->
## Page 15 — AS06 Gantry auto-steering fault

| Possible cause | Part | How often |
|---|---|---|
| Lane guide sensor dirty or knocked out of line | Lane guide sensor | common |
| Lane guide line damaged in the pavement | Yard lane guide line | occasional |
| Gantry wheel encoder signal unstable | Gantry encoder | occasional |

### Lane guide sensor dirty or knocked out of line

**Typical signs.** The crane wanders in every lane and the operator must correct by hand; mud or rubber dust covers the sensor under the sill beam; the bracket shows a fresh knock; it started after rain or washing.

**Evidence.** Lane guide sensor in dirty or misaligned

**Procedure: Clean and align the lane guide sensor**

Before you start: Work permit issued; Crane parked clear of the truck lane with wheels chocked.

1. Clean the sensor face
2. Check the bracket and the height above the ground against the plate
3. Align the sensor to the centre mark
4. Travel one full lane on auto-steering and watch the offset

### Lane guide line damaged in the pavement

**Typical signs.** Auto-steering drops out in one lane; it happens at the same place every time; other lanes are fine; new pavement repair or a deep rut at that place.

**Evidence.** Lane guide signal in drops at one place or absent; When the fault or warning comes eq at same place (also seen with other causes)

**Procedure: Report and bridge the damaged lane guide line**

Before you start: no special precondition.

1. Mark the place where the signal drops
2. Steer by hand through that place at low speed
3. Report the location to the yard civil team for repair
4. After the repair, travel the lane on auto-steering

<!-- page 16 -->
## Page 16 — AS06 Gantry auto-steering fault (continued)

### Gantry wheel encoder signal unstable

**Typical signs.** The crane crabs, with one side ahead of the other; the two side speeds on the screen do not agree at steady travel; the gantry moves in jerks.

**Evidence.** Gantry wheel encoder signal in jumping or no signal; How the crane tracks when travelling eq off to one side (also seen with other causes); How the gantry moves eq jerks (also seen with other causes)

**Procedure: Repair the gantry wheel encoder**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Crane parked clear of the truck lane with wheels chocked.

1. Find the side whose speed reading jumps
2. Check the encoder coupling, cable and plug
3. Replace the faulty part
4. Travel one lane and confirm both sides read the same speed

<!-- page 17 -->
## Page 17 — SW07 Anti-sway fault

| Possible cause | Part | How often |
|---|---|---|
| Sway angle sensor out of calibration or not reading | Sway angle sensor | common |
| Anti-sway rope slack | Anti-sway rope | occasional |
| Anti-sway damper gives no torque | Anti-sway damper | rare |

### Sway angle sensor out of calibration or not reading

**Typical signs.** The spreader hangs still but the screen shows an angle; the trolley makes small corrections with no sway to correct; it started straight after a change or repair.

**Evidence.** Sway angle sensor in offset or no signal; What happened before the fault first appeared eq change or repair (also seen with other causes)

**Procedure: Calibrate the sway angle sensor**

Before you start: Work permit issued; Wind below the working limit; Fall protection worn and anchored.

1. Hang the empty spreader free in calm wind
2. Check the sensor mounting and its plug
3. Zero the sensor with the spreader still
4. Make three trolley moves and confirm the spreader settles

### Anti-sway rope slack

**Typical signs.** The spreader keeps swinging for a long time after the trolley stops; one of the diagonal ropes hangs loose; landing on a container takes several tries; it has grown worse slowly over days or weeks.

**Evidence.** Anti-sway rope eq slack; Spreader swing after the trolley stops eq keeps swinging (also seen with other causes); How the trouble has developed eq grew slowly (also seen with other causes)

**Procedure: Tension the anti-sway rope**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack; Fall protection worn and anchored.

1. Land the spreader
2. Inspect the slack rope along its length and at both ends
3. Tension to the mark on the tensioner
4. Make three trolley moves and time how fast the swing dies

<!-- page 18 -->
## Page 18 — SW07 Anti-sway fault (continued)

### Anti-sway damper gives no torque

**Typical signs.** The spreader keeps swinging for a long time after the trolley stops; the anti-sway ropes are tight; one damper drum turns freely by hand; a hot or burnt smell at the damper.

**Evidence.** Anti-sway damper in no torque or overheated; Spreader swing after the trolley stops eq keeps swinging (also seen with other causes)

**Procedure: Replace the anti-sway damper**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack; Fall protection worn and anchored.

1. Land the spreader and take the tension off the anti-sway rope
2. Check the damper supply and its plug
3. Replace the damper unit if the supply is good
4. Tension the rope and make three trolley moves

<!-- page 19 -->
## Page 19 — HT08 Hoist and trolley fault

| Possible cause | Part | How often |
|---|---|---|
| Hoist speed feedback unstable or lost | Hoist encoder | occasional |
| Hoist brake slow to release | Hoist brake | occasional |
| Trolley cable chain snagged or broken | Trolley cable chain | occasional |

### Hoist speed feedback unstable or lost

**Typical signs.** The hoist hunts at steady speed or trips as soon as it is commanded; a ticking sound at the back of the hoist motor; it started after rain or washing.

**Evidence.** Hoist encoder signal in jumping or no signal; What happened before the fault first appeared eq rain or washing (also seen with other causes)

**Procedure: Repair the hoist speed feedback**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Remove the encoder cover
2. Check the coupling, the plug and the cable for water and looseness
3. Replace the worn or wet part
4. Run the hoist slowly up and down and confirm a steady speed reading

### Hoist brake slow to release

**Typical signs.** The hoist motor hums and strains before the load moves; a hot smell from the brake after a few lifts; it is worst on a cold morning.

**Evidence.** Hoist brake release in slow release or not releasing; When the fault or warning comes eq cold morning (also seen with other causes)

**Procedure: Service the hoist brake release**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Confirm the spreader is landed and the ropes are slack
2. Check the brake supply and the release unit
3. Set the air gap to the value on the brake plate
4. Release and close the brake ten times without load
5. Lift a light container and confirm a clean start

<!-- page 20 -->
## Page 20 — HT08 Hoist and trolley fault (continued)

### Trolley cable chain snagged or broken

**Typical signs.** The trolley trips on the girder; it happens at the same place every time; the cable chain lies twisted in its trough; a cracking noise when the trolley passes that place.

**Evidence.** Trolley cable chain in snagged or broken link; When the fault or warning comes eq at same place (also seen with other causes)

**Procedure: Free and repair the trolley cable chain**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Fall protection worn and anchored.

1. Stop trolley travel
2. Clear the trough and lay the chain straight
3. Replace broken links and any cable with a damaged sheath
4. Travel the full girder length slowly and watch the chain

<!-- page 21 -->
## Page 21 — SL09 Spreader lock fault

| Possible cause | Part | How often |
|---|---|---|
| Landing sensor bracket bent or its pin seized | Spreader landing sensor | common |
| One twistlock signal disagrees with the others | Spreader twistlock | common |
| Spreader cable plug loose at the headblock | Spreader cable | occasional |

### Landing sensor bracket bent or its pin seized

**Typical signs.** The spreader sits flat on the container but the locks stay blocked; one landed light is off; it follows a knock or a hard landing.

**Evidence.** Landing sensor bracket and pin by eye eq bent or seized; Landed signals on the spreader in partial or none (also seen with other causes); What happened before the fault first appeared eq knock or hard landing (also seen with other causes)

**Procedure: Straighten the landing sensor bracket and free the pin**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Find the corner without a landed signal
2. Free the pin and check that it springs back
3. Straighten or replace the bracket and set the sensor gap
4. Land on a container three times and confirm all four signals

### One twistlock signal disagrees with the others

**Typical signs.** All four locks turn by eye; one lock light is the odd one out; it follows a knock or a hard landing.

**Evidence.** Twistlock feedback eq one differs; What happened before the fault first appeared eq knock or hard landing (also seen with other causes)

**Procedure: Reset the odd twistlock signal sensor**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Find the corner whose signal is the odd one
2. Check the sensor, its target and its plug
3. Set the gap and lock the bracket
4. Lock and unlock five times on a container and confirm the signals

<!-- page 22 -->
## Page 22 — SL09 Spreader lock fault (continued)

### Spreader cable plug loose at the headblock

**Typical signs.** Several spreader lights flicker together; the fault comes when the spreader swings; it started straight after a change or repair; the plug latch is not fully home.

**Evidence.** Spreader cable and connector in intermittent or lost; Landed signals on the spreader in partial or none (also seen with other causes); What happened before the fault first appeared eq change or repair (also seen with other causes)

**Procedure: Re-seat the spreader cable plug**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Spreader landed and ropes slack.

1. Land the spreader and switch off spreader power
2. Open the plug and check for water and bent pins
3. Dry or replace the plug, then close the latch fully
4. Confirm every spreader signal with the spreader hanging and landed

<!-- page 23 -->
## Page 23 — CP10 Container position detection fault

| Possible cause | Part | How often |
|---|---|---|
| Stack height laser distance sensor dirty or out of line | Stack height sensor | common |
| Trolley row position switch not made or stuck | Trolley row switch | occasional |
| Gantry bay position drifting from the yard marks | Gantry position encoder | occasional |
| Hoist height reference lost | Hoist position encoder | rare |

### Stack height laser distance sensor dirty or out of line

**Typical signs.** The crane slows far above the stack or refuses to lower over an empty slot; the stack height on the screen is wrong in every row; worse after rain or on dusty days.

**Evidence.** Stack height laser distance sensor in dirty window or misaligned; Hoist speed against the lever eq held slow by the crane (also seen with other causes)

**Procedure: Clean and align the stack height laser distance sensor**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Fall protection worn and anchored.

1. Clean the sensor window with a soft cloth
2. Check the bracket for knocks and loose bolts
3. Align the sensor to the reference mark on the ground
4. Compare the measured height with a stack of known height

### Trolley row position switch not made or stuck

**Typical signs.** The trolley stops over the row, but the row number on the screen is wrong or blank; the trouble is at one row only; the switch flag on the girder is bent or loose.

**Evidence.** Trolley row position switch in not made or stuck on

**Procedure: Reset the trolley row position switch**

Before you start: Work permit issued; Crane isolated, locked out and tagged; Fall protection worn and anchored.

1. Park the trolley at the row that is not seen
2. Check the switch, its flag and its cable
3. Set the gap, or replace a switch that does not change state
4. Travel across all rows and confirm each row number

<!-- page 24 -->
## Page 24 — CP10 Container position detection fault (continued)

### Gantry bay position drifting from the yard marks

**Typical signs.** The crane stops a little short of the bay mark or a little past it; the error grows with the distance travelled and is worse on wet pavement; the truck driver has to move to meet the spreader; it has grown worse slowly over days or weeks.

**Evidence.** Gantry bay position against the yard marks in drifting or no signal; How the trouble has developed eq grew slowly (also seen with other causes)

**Procedure: Re-reference the gantry bay position**

Before you start: Work permit issued; Crane parked clear of the truck lane with wheels chocked.

1. Check the measuring wheel or encoder for slip and wear
2. Check the encoder cable and plug
3. Replace the worn part
4. Drive to the reference mark and set the bay position
5. Travel five bays and compare with the yard marks

### Hoist height reference lost

**Typical signs.** The crane limits hoist speed by itself; it began after a power cut or an encoder change; the height on the screen shows dashes; stacking is blocked in every row.

**Evidence.** Hoist height reference eq lost; Hoist speed against the lever eq held slow by the crane (also seen with other causes); What happened before the fault first appeared eq power cut or quick restart (also seen with other causes)

**Procedure: Re-reference the hoist height**

Before you start: Work permit issued; Wind below the working limit.

1. Raise the empty spreader slowly to the upper reference limit switch
2. Confirm the height value is taken over at the switch
3. Lower to the ground and compare the reading with the zero mark
4. Stack one container on a stack of known height

<!-- page 25 -->
## Appendix A — Routine checks

| Interval | Check |
|---|---|
| Every shift | Fuel level; tyres by eye; wheel turning to both positions; twistlock and landed lights; brake action on the first lift |
| Weekly | Tyre pressures; fuel filter water bowl; radiator face; battery room and drive cabinet filters; wheel drive chains |
| Monthly | Hoist and anti-sway ropes along their full length; wheel turning lock pins and hydraulic hoses; lane guide sensor height |
| Six-monthly | Battery module balance record; braking resistor elements; position reference checks against the yard marks; limit switch function tests |

Tyre and rope discard decisions follow the standards used by the terminal, not this table.

