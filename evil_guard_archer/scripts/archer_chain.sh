set -e
set -o pipefail
cd /home/user/work
source /home/user/benv.sh
echo "### 1 reskin $(date -u +%H:%M:%S)"; python3 -u archer_reskin.py 2>&1 | tail -14
echo "### 1.5 rip arm/torso seam $(date -u +%H:%M:%S)"; RIP_OFFSET=0.0015 SIDE_FROM=weights blender --background --python archer_rip_seam.py 2>&1 | grep -E "spanning|originals|no weight|repaired|weight rows|Error|Traceback"
echo "### 1.6 seam lip + hem $(date -u +%H:%M:%S)"; LIP_SHAVE=1 LIP_CONTACT=0 blender --background --python archer_rip_lip.py 2>&1 | grep -E "in:|islands|debris|shaved|rings|recessed|lip quads|out:|Error|Traceback"
echo "### 2 grounding loop + merge $(date -u +%H:%M:%S)"; MAXPASS=3 python3 -u archer_ground.py 2>&1 | tail -20
cp export/archer/archer_final.glb /home/user/3d-Human/evil_guard_archer/preview/model/archer.glb
echo "### 3 audit merged $(date -u +%H:%M:%S)"; python3 -u archer_audit.py 2>&1 | tail -8
echo "### 3.2 stretch+tear all clips $(date -u +%H:%M:%S)"; python3 -u archer_stretch_all.py 2>&1 | tail -6; python3 -u archer_tear_mm.py 2>&1 | tail -8
echo "### 4 rigidity $(date -u +%H:%M:%S)"; python3 -u archer_rigidity.py 2>&1 | tail -30
echo "### 5 sheets $(date -u +%H:%M:%S)"; python3 -u archer_proof.py /home/user/3d-Human/evil_guard_archer/preview/model/archer.glb 2>&1 | tail -8
echo "### 5.5 armpit probes $(date -u +%H:%M:%S)"; GLB=/home/user/work/export/archer/archer_final.glb blender --background --python archer_armpit.py 2>&1 | grep -E "^probe|missing clip|Error" | tail -12
echo "### 6 xray $(date -u +%H:%M:%S)"; python3 -u archer_xray.py 2>&1 | tail -8
echo "### CHAIN DONE $(date -u +%H:%M:%S)"
