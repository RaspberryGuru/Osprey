# Osprey A07 | Integrated wing roof with H60 roots

Open Osprey-A07.html locally in a WebGL browser. Choose **Wing root** and click **Show A06** to compare the same view. **Pod released** lets you move the tub vertically for ground service. **Roof underside** isolates the centre section and spars. **Open bay** shows the removable equipment. Use **Skeleton** for the surrounding structure. Drag to rotate, Shift-drag to pan, scroll to zoom and click to identify parts.

## Geometry

The STEP assembly uses millimetres. Positive x runs aft, y to starboard and z upward. Flight_Module carries the wing, roof, spars, drives, booms and H-tail. Open_Top_Pod carries the equipment, belly camera and skids.

A07 retains the A06 wing height, 60 mm below A05, and the 1,800 mm span. The inboard loft restores the A05 section law used for H60 with its centreline droop and thickness taper. The correction fades over each inner 290 mm. The pod exterior and both wing roots are united before hollowing the bay. A horizontal cut at z = −84 mm divides this shape into a one-piece centre wing and roof above and a flared tub below. The wider shoulders go with the pod to avoid an overhanging lip during removal. The tub reaches 327.4 mm across the fairings. The nominal 184 mm body core and equipment layout are unchanged. There is a distinct intersection line where the roots meet the body. A tangent fillet there would be a separate shape change.

## Checks and limits

The STEP file was read back as a valid 67-solid assembly. The roof with both roots is a single solid. The lower shell is also one solid. The seven internal boxes fit in the CAD cavity. Main and secondary spars are 14 and 8 mm in diameter with axes at x = 74 and 156 mm, both at z = −56 mm. Each has 0.30 mm nominal radial clearance in the wing bores. The closest equipment envelope is the flight controller, 5 mm below the main spar. The next closest is the Pi at 14 mm. See build.log and Section.png.

Checks cover static nominal geometry. The slider illustrates the intended motion. Seam tolerances, latches, trays, wiring, connectors, insertion paths, deflection and vibration clearance remain open. Mounts, blades and drives are simplified. Fairings represent exterior volumes pending shell design. No manufacturing, structural or aerodynamic validation is implied. H60 used overlapping geometry in an earlier aerodynamic study. Its performance estimate does not transfer directly to A07. No A07 CFD has been run.

## Rebuild

Use Python with CadQuery 2.8 and NumPy in this directory. Leave CAMERA unset for the belly configuration.

1. Run `python model.py` for STEP, display mesh and checks.
2. Run `python viewer.py` for the standalone HTML. Three.js and its license are included. The reference file contains the A06 roof and tub display meshes. The other 65 display meshes are identical across both revisions.
3. Run `python slice.py` and `python section.py` for a section from the STEP at the main spar. The drawing uses Matplotlib.
4. Optional screenshots use Playwright with Chromium at /usr/bin/chromium. Run `python render.py` for preset views and `python compare.py` for Comparison.png and toggle checks. The latter uses reference-section.json from A06.

The mass module supplies inherited envelope dimensions and locations. Its weight and centre of gravity estimates have not been updated for A07.
