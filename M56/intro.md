# Osprey · M5.6  /  Cruise shape search
**Choose Runtime → Change runtime type → CPU, then Runtime → Run all.** Approve the Drive mount in the account that should receive the results. Leave `MODE = flight` to start the aircraft campaign. No earlier notebook, uploaded mesh or GitHub login is required. The separate `box` mode exercises the software in one short generation.

**Compute.** Double-precision OpenFOAM runs on one CPU core. Optional CUDA accelerates the Gaussian process kernel calculations only. A premium GPU offers little benefit here. On any paid runtime enter the actual displayed rate in `CU_HOUR`. Zero means unmetered CPU. Time and CU limits are cumulative for this mode. CU accounting estimates active notebook time with 20% added. It cannot read your balance or include all idle time.

**Resume.** Run all again in the same Drive account. Increase the cumulative limit if exhausted. Use a single writer. The notebook never requests runtime deletion. Disconnect manually when finished to stop charges.

**Results** are in `MyDrive/Osprey/M56-v1/flight/`. Open the downloaded `dashboard.html` for loads and the finalist review, or `geometry.html` to compare shapes. The report ZIP omits the restart fields. Leave the working directory in Drive to resume. The first reference must reproduce the archived 2° result. A HOLD is a screening decision, not flight clearance.
