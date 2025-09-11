pyinstaller --onefile `
    --windowed `
    --add-data="logo;logo" `
    --add-data="sign.js;." `
    --add-binary=".venv\Lib\site-packages\py_mini_racer\mini_racer.dll;." `
    --add-data=".venv\Lib\site-packages\py_mini_racer\icudtl.dat;." `
    --add-data=".venv\Lib\site-packages\py_mini_racer\snapshot_blob.bin;." `
    --icon=./logo/icon.ico `
    --name liveget .\main.py