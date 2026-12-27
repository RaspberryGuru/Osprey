date -u +%T
for i in native6 native8 native10 voxel6 wide6 far6 order6 order8 adapt6 pilot6; do
 if test -f "$i/mesh.log";then
  echo -n "$i "
  if test -f "$i/forces.log";then
   grep '^Time = ' "$i/forces.log"|tail -1|tr '\n' ' '
   tail -1 "$i/postProcessing/loads/0/coefficient.dat" 2>/dev/null|awk '{print $2*47.78676,$4*47.78676,$6}'
   if grep -q '^End' "$i/yplus.log" 2>/dev/null;then echo PASS;fi
  elif test -f "$i/check.log";then grep -E 'Failed|Mesh OK|cells: ' "$i/check.log"|tail -2
  else grep -E '(^Layer addition|^Detected .* illegal|^Mesh |^Finished meshing|^Snapped|^Refined mesh|^After refinement shell|^After introducing baffles)' "$i/mesh.log"|tail -1;fi
 fi
done
cat full.log; cat /sys/fs/cgroup/memory.current
