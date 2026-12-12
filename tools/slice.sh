set -e
mkdir -p slice
for file in Print/trials/Trial*.stl Print/*.stl; do
 part=$(basename "$file" .stl)
 opts=()
 case $part in P04|P09) opts+=(--support-material);; esac
 case $part in P06|P07|P08|P09|P10) opts+=(--fill-density 100% --fill-pattern rectilinear);; esac
 prusa-slicer --load Print/profile.ini --export-gcode "${opts[@]}" -o "slice/$part.gcode" "$file" >slice/$part.log 2>&1
 grep -F 'filament used [g]' "slice/$part.gcode" |head -1
done
