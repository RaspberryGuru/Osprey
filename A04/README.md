# Osprey A04 | Pitch camera alternatives

Each folder has an offline A04.html viewer. Use Camera and drag the slider from forward (0°) to nadir (90°). Camera view isolates the pod. Other aircraft views retain both tail variants. STEP poses are forward. These are packaging alternatives for a servo and angle sensor, with no controller implementation. Both remain attached to the removable avionics pod.

| Estimated or sampled quantity | Belly | Nose |
|---|---:|---:|
| Pivot x,y,z in mm | 74,0,−223 | −436,0,−158 |
| Pivot to FC centre | 160 mm | 519 mm |
| Reference mass with provisional additions | 3.805 kg | 3.791 kg |
| Inverted V CG aft of root LE | 79.1 mm | 70.1 mm |
| CSI path before motion allowance | 348 mm | 757 mm |
| Clearance from lens face rim to level ground at 90° | 14 mm | 18 mm |
| Skid plane below datum | 268 mm | 207 mm |

For downward visual odometry consider the belly option at 45–90° down. Choosing the nose preserves a full forward view and avoids taller skids. The belly arrangement is exposed during a skidless or uneven landing. Ground clearance is geometric only. Neither arrangement includes a crash guard. The nose option cuts back the forebody and offsets the pitot. Recheck its flow quality. A 49 g allowance for mount and drive is unverified. The belly carries 24 g extra for extended skids. The nose carries 10 g additional wiring. No new drag or endurance estimate is claimed.

## Visibility test

optics.py casts 17 × 11 rays uniformly spaced on an assumed rectilinear 66° × 41° image plane at each integer degree. The starting point is the lens face centre. The mesh includes the static V-tail assembly and excludes the rotating camera itself and wiring. This approximates external obstruction only. It does not model an actual entrance pupil, rotating blades, image quality, airframe flex, clipping by a lens guard or aircraft attitude. The grid can miss narrow objects between rays. sweep.csv reports counts, first-hit parts and lens-face rim clearance, excluding the bezel. Counts are samples, not pixel percentages. Camera mode shows the untrimmed field outline and optical axis. The visibility readout always uses the V-tail dataset.

## Odometry and service

A commanded angle cannot substitute for the true exposure-time angle. If the camera moves, associate each image with synchronized measured tilt and a calibrated camera-to-IMU transform including the offset of the optical centre from the pivot. Treat samples during motion or stale feedback as unusable until validated. First assess fixed-angle data and repeatability after cycling. No Pi or FPGA data connection to the FC is added.

The coloured paths in Wiring are illustrative bundle routes. The moving flex tail, connector service loop, bearings, through-holes and retention details are unfinished. Check ribbon fatigue and electrical integrity with actual hardware. Check actuator interference, loss-of-power pose, physical limit stops and camera clearances before any flight. No CFD, FEA, electrical or control validation has been performed.

## Regeneration

Python 3.12 with CadQuery 2.8, VTK 9.6, NumPy and SciPy. From either folder export CAMERA=Belly or CAMERA=Nose to match. Run python ../mass.py, python ../model.py, python ../optics.py and python ../viewer.py in order. Optional render.py uses Playwright and Chromium. The HTML is self-contained and uses bundled Three.js.
