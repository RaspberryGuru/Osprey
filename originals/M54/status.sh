date -u
for i in native6 native8 native10 voxel6 wide6 far6 order6 order8 adapt6; do
 if test -f "$i/mesh.log";then
  echo -n "$i "
  if test -f "$i/forces.log"; then
    grep -a '^Time = ' "$i/forces.log"|tail -1|tr '\n' ' '
    tail -1 "$i/postProcessing/loads/0/coefficient.dat" 2>/dev/null|awk '{print $2*47.78676,$4*47.78676,$6}'
    tail -1 "$i/forces.log" | cut -c1-90
  elif test -f "$i/check.log";then tail -5 "$i/check.log" |head -4
  else grep 'cells:' "$i/mesh.log"|tail -1;tail -2 "$i/mesh.log"|cut -c1-95;fi
 fi
done
ps -eo etime,pcpu,rss,comm |grep -E 'snappy|simpleFoam|python|checkMesh'
