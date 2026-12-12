#!/bin/sh
# RUN T21: wait until a build folder holds N workbooks of a kind (or the log shows a failure)
# usage: sh tools/t21_wait_build.sh DIR KIND N LOG
dir=$1; kind=$2; n=$3; log=$4
while :; do
  have=$(ls "$dir"/*."$kind".xlsx 2>/dev/null | wc -l)
  [ "$have" -ge "$n" ] && break
  grep -q "Traceback" "$log" 2>/dev/null && break
  sleep 20
done
echo "have $have of $n"
tail -3 "$log"
