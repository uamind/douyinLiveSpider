from source import *

# basePATH 初始化 支持pyinstaller
LIBRARY_PATH = resource_path()
RUN_PATH = run_path()
PLATFORM = get_platform()
VERSION = "1.0.0"
# 作者信息
TELEGRAM = "https://t.me/BurialBl"
AUTHOR = f"By:PeterParker Tg:{TELEGRAM}"

M_TITLE = f"抖音直播间助手 {VERSION} {AUTHOR}"
F_TITLE = "筛选结果"
U_TITLE = "筛选用户信息"
A_TITLE = "添加直播间"

ICON_BASE_PATH = os.path.join(LIBRARY_PATH, "logo")
if PLATFORM == "mac":
    ICON_PATH = os.path.join(ICON_BASE_PATH, "icon.icns")
else:
    ICON_PATH = os.path.join(ICON_BASE_PATH, "icon.ico")


DARK_AMBER_THEME = "dark_amber.xml"
DARK_BLUE_THEME = "dark_blue.xml"
DARK_CYAN_THEME = "dark_cyan.xml"
DARK_GREEN_THEME = "dark_lightgreen.xml"
DARK_PINK_THEME = "dark_pink.xml"
DARK_PURPLE_THEME = "dark_purple.xml"
DARK_RED_THEME = "dark_red.xml"
DARK_YELLOW_THEME = "dark_yellow.xml"

LIGHT_AMBER_THEME = "light_amber.xml"
LIGHT_BLUE_THEME = "light_blue.xml"
LIGHT_BLUE_500_THEME = "light_blue_500.xml"
LIGHT_CYAN_THEME = "light_cyan.xml"
LIGHT_CYAN_500_THEME = "light_cyan_500.xml"
LIGHT_GREEN_THEME = "light_lightgreen.xml"
LIGHT_LIGHTGREEN_500_THEME = "light_lightgreen_500.xml"
LIGHT_ORANGE_THEME = "light_orange.xml"
LIGHT_PINK_THEME = "light_pink.xml"
LIGHT_PINK_500_THEME = "light_pink_500.xml"
LIGHT_PURPLE_THEME = "light_purple.xml"
LIGHT_PURPLE_500_THEME = "light_purple_500.xml"
LIGHT_RED_THEME = "light_red.xml"
LIGHT_RED_500_THEME = "light_red_500.xml"
LIGHT_TEAL_THEME = "light_teal.xml"
LIGHT_TEAL_500_THEME = "light_teal_500.xml"
LIGHT_YELLOW_THEME = "light_yellow.xml"
