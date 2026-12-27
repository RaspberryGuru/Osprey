set -eu
until grep -q '^End' quarter/forces.log ;do sleep 20;done
python metrics.py old half quarter > steps.log
if ! grep -q -E 'FOAM FATAL|Caught signal' flow6/forces.log;then
 bash time.sh limited8 flow8 .001 1
fi
