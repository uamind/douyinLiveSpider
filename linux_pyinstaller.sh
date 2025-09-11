pyinstaller --onefile \
    --windowed \
    --add-data="logo:logo" \
    --add-data="sign.js:." \
    --add-binary=".venv/lib/python3.11/site-packages/py_mini_racer/libmini_racer.so:." \
    --add-data=".venv/lib/python3.11/site-packages/py_mini_racer/icudtl.dat:." \
    --add-data=".venv/lib/python3.11/site-packages/py_mini_racer/snapshot_blob.bin:." \
    --icon=./logo/icon.png \
    --name liveget ./main.py