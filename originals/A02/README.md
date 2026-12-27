# Osprey A02 | Integration review

Open viewer.html offline in a WebGL browser. Choose Service to see the underside with the cover removed. Click parts for dimensions. Port and Starboard refer to the aircraft looking forward. Coordinates in mm start at root leading edge with x aft, y starboard and z up. A01 remains separate.

## Access

The 638 × 174 opening faces down. Support the aircraft at its structure before removing the lower cover, which carries both skids. Isolate both energy sources before service. Keep the installed carriers on the ceiling and withdraw the desired module downward after disconnecting its plugs and releasing its retainers. The camera stays in the nose and GNSS stays external. Cover fasteners, strain relief, battery straps, tool clearance and plug geometry are deferred. The assembly is a packaging study.

The swept rectangular envelope of each of seven modules clears the other installed bodies and carriers over 250 mm downward after cover removal. The test excludes cables, tools and connectors. It does not certify removal with actual harnesses fitted. The converter opening and receiver side are especially tight. Verify actual board revisions and port locations before cutting access features.

Allow 37 mm between Pi and FPGA bodies for their facing connectors, 36 mm between Pi and flight controller, and 7 mm from the converter to the forward wall with 7.5 mm to the divider face. Orient converter terminals laterally. Use the 29 mm corridors alongside the FPGA for strain relief where compatible with its port map. Check signal integrity and cable bend limits for PCIe and the longer camera ribbon. Route paired high-current conductors separately from signal cables and protect crossings. Do not route switching nodes or unfiltered supply loops through the compute bay. The divider is mechanical only. Test power ripple and EMI at peak FPGA load and across motor speed.

## Structure and GNSS

A 22 mm diameter crossbeam envelope spans the two boom centres 630 mm apart. The rear clamp carries the motor at x 530 mm. The boom sockets tie into paired braces beside the saddle. This removes the cantilevered spine. Joint overlap represents attachment zones. Structural qualification still needs joint design, bending, torsion, rotor vibration, and boom load transfer analysis. Check effects of the beam in rotor flow.

The GNSS and compass sit on a port fin pedestal. Plan a nonmagnetic mount and route signal wiring along the port boom, keeping propulsion wiring on the other side. Check the long UART and compass bus for rise time, noise, voltage drop and errors. Fin vibration, sky visibility, magnetic bias versus throttle and GNSS reception with all radios and compute active need measurement. Separation alone cannot establish compatibility.

## Mass and scope

The assumed 3,591 g breakdown places CG at (73.0, −0.9, −40.2) mm. Reusing the previous neutral point gives a conditional 12.9% static margin. The wider pod, longer nose and new structural members invalidate direct reuse of A01 drag and endurance results. No CFD, FEA or flight tests were performed. The lateral stability concern remains open.

Use Python 3.12, CadQuery 2.8.0 and NumPy. Run python mass.py then python model.py from this directory. The latter checks the removal paths and STEP re-import, and writes the offline viewer. Equipment definitions live in mass.py. Render optional illustrations with diagram.py (Matplotlib) and render.py (Playwright and Chromium). Viewer dependency Three.js r150.1 is bundled with its license.
