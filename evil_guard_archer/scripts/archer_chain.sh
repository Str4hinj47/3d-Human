set -e
cd /home/user/work
source /home/user/benv.sh
echo "### 1 reskin $(date -u +%H:%M:%S)"; python3 -u archer_reskin.py 2>&1 | tail -14
echo "### 2 grounding loop + merge $(date -u +%H:%M:%S)"; MAXPASS=3 python3 -u archer_ground.py 2>&1 | tail -20
echo "### 3 audit merged $(date -u +%H:%M:%S)"; python3 -u archer_audit.py 2>&1 | tail -8
echo "### 4 rigidity $(date -u +%H:%M:%S)"; python3 -u archer_rigidity.py 2>&1 | tail -30
echo "### 5 sheets $(date -u +%H:%M:%S)"; python3 -u archer_proof.py /home/user/3d-Human/evil_guard_archer/preview/model/archer.glb 2>&1 | tail -8
echo "### 6 xray $(date -u +%H:%M:%S)"; python3 -u archer_xray.py 2>&1 | tail -8
echo "### CHAIN DONE $(date -u +%H:%M:%S)"
