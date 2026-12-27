#!/usr/bin/env bash
set -e
export OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg
mkdir -p raw
case "${1:-check}" in
check)
    python proof.py
    ;;
audit)
    python audit.py > audit.log
    python reference.py > reference.log
    python interface.py > interface.log
    python same.py
    python smooth_pulse.py > smooth.log
    python phase.py
    ;;
section)
    python build.py
    python vector.py
    python monitor.py
    python balance.py
    for kind in base seal native; do
      for mm in 6 3; do python vrun.py "$mm" "$kind"; done
    done
    python vrun.py 6 base .5
    python vrun.py 6 seal .5
    python vrun.py 6 half
    python vrun.py 6 nativeseal
    python vrun.py 6 sealnodamp
    python vrun.py 6 seal 0 10 1.5
    python vrun.py 3 smoothseal
    python field.py 6 smoothseal
    python field.py 6 base
    python field.py 6 base 0 30
    python field.py 3 base
    python rest.py 6 base
    python rest.py 6 seal
    python longer.py
    python vrun.py 1.5 native
    ;;
fitted)
    # From a shell with a working OpenFOAM v1912 environment
    bash seed.sh
    for d in 0 1 2 3; do bash wall.sh "$d"; done
    bash order.sh
    ;;
plots)
    python summary.py
    python profiles.py > profiles.log
    python figure.py
    python zones.py > zones.log
    python report.py
    ;;
*) echo 'Use check, audit, section, fitted or plots'; exit 2;;
esac
