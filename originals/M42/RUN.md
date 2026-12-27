# Reproducing M4.2

Read REVIEW.md first. Open Osprey.html locally with WebGL enabled. The viewer embeds the models, pressure maps and Three.js. For numerical review, use results.csv and histories.png. Recompute tables from archived histories by running the following from M42 with Python 3, NumPy and Matplotlib.

```
python stats.py
python report.py > REVIEW.md
python plot.py
python fit.py
```

To rebuild the viewer install Python VTK and run python buildview.py. Optional screenshot generation uses Playwright and /usr/bin/chromium. The licence for the embedded renderer is included.

## Fresh solver runs

Work in a clean directory with the supplied scripts, input STLs, polar tables and A04 sibling inputs. Leave out old case directories. Adjust env, solve, post, section and xfoil to your installation. The workspace used unpacked Debian OpenFOAM v1912 under /tmp/foam and /tmp/foam3, Python VTK and SciPy under /tmp/cad, Gmsh Python under /tmp/gm and XFOIL under /tmp/xf. Use Bash. No binaries or volume fields are included.

```
python wing.py
python body.py
python tip.py
for n in 12 16 20
do
  bash job W "$n" && bash second W"$n" || exit 1
done
for name in Base Round Root Tip
do
  bash job "$name" 12 || exit 1
done
bash section 42 .016
bash section 43 .011
python reference.py
```

Base.stl is the archived A04 belly H-tail surface from M4.1. Geometry regeneration for the other pod shapes needs several GB of RAM. For optional new polars, start without existing polar files, compile the Debian-specific workaround with gcc -shared -fPIC ieee.c -o ieee.so and run bash xfoil. Inspect missing samples and solver warnings before rerunning reference.py. The workaround suppresses fatal Fortran arithmetic traps. Prefer a native build without the workaround when available.
