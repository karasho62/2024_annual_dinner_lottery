import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.argv+=['--imported']
from review25 import *
setup()
sc.cycles.samples=4
action('arm_both_heart_hollow')
for i in range(144):
 if '--until' in sys.argv and time.time()>=float(opt('until')):break
 if (out/('%04d.png'%i)).exists():continue
 view(0,1.124,2.54,846,1000,i*2.5,0)
 photo('%04d'%i)
