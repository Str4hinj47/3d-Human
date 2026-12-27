#!/bin/bash
# usage: lips.sh OUTNAME  -> renders face close-up and crops the mouth
cd /home/user/3d-Human/blender-work/headless
export LD_LIBRARY_PATH=$PWD/al2/lib:$PWD/al2023/lib
timeout 150 node shot.mjs http://127.0.0.1:8080/index.html $PWD/$1.png '#face' 2>&1 | grep -a -A2 -i "error:" | head -4
/home/user/3d-Human/blender-work/venv/bin/python -c "
from PIL import Image
im=Image.open('$1.png'); im.crop((570,520,710,600)).resize((840,480),Image.LANCZOS).save('$1_lips.png'); print('crop ok')"
