# Osprey workspace archive

The original workspace was recovered after the initial reconstruction. This snapshot preserves selected original source, CAD, HTML, reports and supporting data. SHA256SUMS covers the original files copied here. A03 and A04 remain at the root of the repository. The separate A07/recovery directory at repository root contains earlier reconstructions.

- [A05](A05), [A06](A06) and [A07](A07) include STEP assemblies, self-contained HTML viewers and source. Download the HTML and open it locally. A07 is the integrated wing lid with curved roots.
- [M54](M54) contains the sealed A07 aerodynamic geometry, surface meshing and CFD study. Its aerodynamic frame differs from the assembly frame.
- [M55](M55) contains the later mesh, cruise and transient scripts, including original tables and the cruise HTML report. Status pages are historical. See [verified results](M55/Verified-results.md).
- Earlier studies and GPU notebooks are historical experiments. Some scripts depend on local paths, delete generated files or auto-disconnect a Colab runtime. Review before use.

Large solver time directories, transient checkpoints, installed tools, build intermediates and most logs are excluded. This is a source archive. Individual experiments may need generated inputs or paths restored. The new Colab cases use selected original volume meshes and initial conditions, packaged separately.
