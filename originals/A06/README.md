# Osprey A06 | Wing as the bay roof

Open Osprey-A06.html in a WebGL browser. Select Pod released and drag the separation slider. Open bay shows the equipment that comes away with the lower tub. Roof underside isolates the single wing centre solid with the two spars. Use the top row to look from a different direction, Shift-drag to pan and click a part to identify it.

The STEP assembly uses millimetres and two groups, Flight_Module and Open_Top_Pod. Coordinates run aft along +x, starboard along +y and up along +z. The A05 wing, drives, booms and tail move down together by 60 mm. The two reshaped roots and upper fuselage are fused before cutting the equipment cavity and spar passages. No separate lid is present. The split lies at z = −84 mm. The main and secondary spar axes are at z = −56 mm. The 14 mm main spar passes over the centreline controller, whose centre moved from −63 to −78 mm. Static separation is 5 mm between the spar and controller envelope. The smallest spacing to the other six boxes is 14 mm.

The 1,800 mm span, tip curvature, washout, belly camera and H-tail layout are retained. These are conceptual solids with simplified drives, mounts, props and spar routing. The pod and roof share a nominal seam with no fit allowance. Latches, docking connectors, support trays, cable paths, wiring slack and travel under tolerances remain open. Box checks use nominal positions, excluding hardware and wiring. No structural, aerodynamic, mass-property or flight validation is implied.

Build with Python, NumPy and CadQuery 2.8. Run model.py then viewer.py in the same folder. The viewer embeds Three.js. The mass module supplies box locations inherited from A05 and is not an updated mass budget. The build log records the STEP round trip, shell containment and CAD spar separation checks.
For the illustrated cross section, run slice.py and then section.py with Matplotlib installed.
