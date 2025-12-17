pyinstaller --onefile --icon=img/icon.ico --version-file=src/sync_folder/version_info.txt src/sync_folder/sync_folder.py

pytest tests/test_sync_folder.py -v --cov=sync_folder --cov-report=html