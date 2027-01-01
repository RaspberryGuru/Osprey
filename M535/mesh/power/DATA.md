# Osprey M5.18.2 · Wind tunnel data

The measured catalogue contains 30 propeller configurations, 205 advancing-flow sweeps and 3,314 distinct samples within those sweeps. It covers 9–12 inch nominal diameters. A propeller can be in the catalogue even when its measured range excludes a given cruise condition.

## Source and reproduction

J. B. Brandt, R. W. Deters, G. K. Ananda, O. D. Dantsker and M. S. Selig (retrieved 30 December 2026), [UIUC Propeller Database, Vols. 1–4](https://m-selig.ae.illinois.edu/props/propDB.html), Department of Aerospace Engineering, University of Illinois at Urbana-Champaign.

Run `python3 catalogue.py` to rebuild `catalogue.json` from the [UIUC archive](https://m-selig.ae.illinois.edu/props/download/UIUC-propDB.zip) or `python3 catalogue.py /path/to/UIUC-propDB.zip` to use a local copy. The script verifies the source SHA-256 before parsing. The archive also matched the MD5 published by UIUC.

| File | SHA-256 |
|---|---|
| UIUC-propDB.zip | `089b66db10391b9a3ad53aac1b95fa63d24bb7130f0dc1e6a4e7d971c5645995` |
| catalogue.json | `45e9303e31b4510f8bb347573ec59528dc22b6169132da388b8800e47a4972d5` |

Every `curves[].file` and available `geometryFile` is an exact archive member path. Each curve retains its own file RPM and the published J, CT and CP values. Static runs and the redundant efficiency column are omitted. Sorting by J and removing 63 exact repeated rows within the same file resolves nonmonotone and repeated endpoints in Volume 4. Partial sweeps with equal or similar RPM stay separate. Use only sweeps covering the requested J, with RPM interpolation confined to the same propeller and blade count.

## Interpreting dimensions and coefficients

Nominal diameter and pitch are in inches. Geometry rows give r/R, c/R and blade angle in degrees. `diameterIn` comes from the label on each corresponding `plots/*_geom.png`. With D in metres and n in revolutions per second, J = V/(nD), thrust = CT ρ n² D⁴ and shaft power = CP ρ n³ D⁵.

- [Volume 1](https://m-selig.ae.illinois.edu/props/volume-1/propDB-volume-1.html) supplies 23 two-blade propellers with approximate digitized geometry. See Brandt and Selig, [AIAA 2011-1255](https://doi.org/10.2514/6.2011-1255).
- [Volume 2](https://m-selig.ae.illinois.edu/props/volume-2/propDB-volume-2.html) supplies the DA4022 and DA4052 research blades. Each family uses its published tested blade stations and diameter for both interchangeable hub configurations, with separate two- and three-blade performance files. This assumes unchanged blade radius across hubs. See Deters et al., [AIAA 2014-2151](https://doi.org/10.2514/6.2014-2151), Table 2.
- [Volume 4](https://m-selig.ae.illinois.edu/props/volume-4/propDB-volume-4.html) supplies APC Thin Electric 12×6, 12×8 and 12×10 curves. The archive lacks their station files and true-diameter plots. Geometry is empty and dimensional calculations use nominal diameter. Dantsker et al., [AIAA 2022-4020](https://doi.org/10.2514/6.2022-4020), describe design revisions across production years. Matching a model name across data sources cannot establish identical geometry.

These isolated propeller measurements exclude airframe interference, motor losses and ESC losses. The measured RPM range establishes data coverage only. Check the actual propeller's operating limits separately.
