# Osprey M5.7 · VelaCFD GPU replay

Use **Runtime → Change runtime type → GPU**, then **Run all**. Choose whichever GPU you have. Accept the Drive prompt in the account that holds your M5.6 results. The default checks **14 cases**. For a faster first look choose **four cases**. An H100 is optional.

**Cell 4 updates in place.** The upper bar counts saved cases. The lower bar follows the active case across both 80-iteration blocks. Live drag, lift and pitch are provisional. The solver uses the final 20 iterations for the reported means. Expand solver notices to review warnings or select **text** in Cell 1 for a scrollable log. This benchmark replays one existing comparison and never starts a new generation.

**Time and cost.** The A100, L4 and H100 use a prebuilt CUDA package. Blackwell tries driver compilation of the bundled PTX. A **T4 requires a source build**, which can take over an hour. If you prefer to avoid a long compile, choose **release only**. Automatic mode also tries a source build if the release cannot run. The source path needs a compatible CUDA toolkit and at least 6 GiB of local disk. A new VM may have to compile again.

Enter Colab’s actual **CU_PER_HOUR** to enable an estimated session cap with 20% added. Leaving zero disables the CU check. Build and benchmark time limits apply per session. This notebook does **not** disconnect the runtime. Disconnect manually after saving the report to stop charges.

**Inputs.** This is a read-only comparison against M5.6. It replays selected designs from fresh initial fields. It never advances evolution or writes to the M5.6 folder. Check the printed reference source before interpreting your results. In auto mode, an absent campaign uses logged Generation 1 references. Use **require Drive results** if you want to stop instead. If needed, set **M56_PATH** to an M5.6 flight report ZIP in Drive.

**Licence.** This notebook downloads [VelaCFD v0.9.0](https://github.com/OmarZaki96/VelaCFD/releases/tag/v0.9.0) under the [PolyForm Noncommercial 1.0.0 licence](https://github.com/OmarZaki96/VelaCFD/blob/v0.9.0/LICENSE.md). Use it only if your intended work is covered. No Vela binary is bundled.
