import sys,json,re,threading,qrcode,httpx,io,traceback, collections
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, 
    QTableWidget, QTableWidgetItem, QMenu,
    QDialog, QLineEdit, QLabel, QFormLayout, QMessageBox, QComboBox, 
    QFileDialog, QSpinBox, QCheckBox, QSizePolicy, QFrame
)
from PySide6.QtCore import Qt, QObject, Signal, Slot, QTimer,QSettings,QThread,QObject
from PySide6.QtGui import QPixmap, QImage, QIcon, QPalette
from liveMan import DouyinLiveWebFetcher
from database import DatabaseManager
from config import *
from PySide6.QtWidgets import QApplication, QWidget
from qt_material import apply_stylesheet
import platform


# 传入uid生成qrcode然后可以显示在个人详情页
def generate_qrcode(uid, box_size=10, border=1):
    """
    根据给定的数据生成二维码并保存为图片文件。

    参数:
    - data (str): 想要编码到二维码中的数据（文本或链接）。
    - box_size (int): 二维码中每个小方块的像素大小，默认为 10。
    """
    base_url = 'https://www.douyin.com/share/user/'
    sec_url = 'https://www.douyin.com/user/'
    qr_data = sec_url + uid
    # 创建一个 QRCode 对象
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=box_size,
        border=border,
    )
    qr.add_data(qr_data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    return img

# --- 辅助函数 ---
def get_live_room_id(url):
    match = re.search(r"live\.douyin\.com/([a-zA-Z0-9]+)", url)
    if match:
        return match.group(1)
    else:
        raise ValueError("无效的直播间链接")

# --- 通讯桥梁：使用 PySide6 信号实现线程安全通信 ---
class DataSender(QObject):
    """
    一个服务类，负责处理数据并将其通过信号发送给 PySide6 GUI。
    """
    data_received = Signal(str, object)
    status_received = Signal(str, dict)

    def __init__(self, parent=None):
        super().__init__(parent)

    @Slot(str, object)
    def process_and_send_data(self, anchor_nickname, data_object):
        """ 槽函数：接收后端的用户数据，并发出信号通知 GUI 更新。 """
        try:
            self.data_received.emit(anchor_nickname, data_object)
        except Exception as e:
            print(f"处理用户数据时发生错误: {e}")

    @Slot(str, dict)
    def process_and_send_status(self, live_id, status_info):
        """ 槽函数：接收后端的直播间状态数据，并发出信号通知 GUI 更新。 """
        try:
            self.status_received.emit(live_id, status_info)
        except Exception as e:
            print(f"处理直播间状态时发生错误: {e}")


class AddRoomDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(A_TITLE)
        self.setWindowIcon(QIcon(ICON_PATH))
        self.url_edit = QLineEdit()
        form = QFormLayout()
        form.addRow("直播间URL:", self.url_edit)
        btn_ok = QPushButton("确定")
        btn_ok.clicked.connect(self.accept)
        layout = QVBoxLayout()
        layout.addLayout(form)
        layout.addWidget(btn_ok)
        self.setLayout(layout)
    def get_url(self):
        return self.url_edit.text().strip()


class UserFilterDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(U_TITLE)
        self.setWindowIcon(QIcon(ICON_PATH))
        # 原有的筛选控件
        self.gender_combo = QComboBox()
        self.gender_combo.addItem("全部")
        self.gender_combo.addItem("男")
        self.gender_combo.addItem("女")

        self.ip_edit = QLineEdit()
        self.msg_edit = QLineEdit()

        self.action_combo = QComboBox()
        self.action_combo.addItem("全部")
        self.action_combo.addItem("进入")
        self.action_combo.addItem("送礼")
        self.action_combo.addItem("发言")
        self.action_combo.addItem("关注")
        self.action_combo.addItem("点赞")

        self.gift_value_spin = QSpinBox()
        self.gift_value_spin.setRange(0, 1000000)

        # 新增的筛选控件
        self.anchor_edit = QLineEdit()
        self.username_edit = QLineEdit()
        
        self.honor_level_spin = QSpinBox()
        self.honor_level_spin.setRange(0, 100)

        self.team_level_spin = QSpinBox()
        self.team_level_spin.setRange(0, 100)

        self.follower_count_spin = QSpinBox()
        self.follower_count_spin.setRange(0, 100000000)

        self.age_spin = QSpinBox()
        self.age_spin.setRange(0, 150)
        
        self.follow_status_combo = QComboBox()
        self.follow_status_combo.addItem("全部")
        self.follow_status_combo.addItem("已关注")
        self.follow_status_combo.addItem("未关注")
        
        self.dedup_checkbox = QCheckBox("去除重复uid，仅保留一个")
        self.dedup_checkbox.setChecked(True)

        form = QFormLayout()
        form.addRow("主播名包含:", self.anchor_edit)
        form.addRow("关注状态:", self.follow_status_combo)
        form.addRow("用户名包含:", self.username_edit)
        form.addRow("荣誉等级≥:", self.honor_level_spin)
        form.addRow("团等级≥:", self.team_level_spin)
        form.addRow("粉丝数≥:", self.follower_count_spin)
        form.addRow("动作:", self.action_combo)
        form.addRow("礼物价值≥:", self.gift_value_spin)
        form.addRow("发言包含:", self.msg_edit)
        form.addRow("性别:", self.gender_combo)
        form.addRow("年龄≥:", self.age_spin)
        form.addRow("IP归属地:", self.ip_edit)
        form.addRow(self.dedup_checkbox)

        btn_ok = QPushButton("确定筛选")
        btn_ok.clicked.connect(self.accept)

        layout = QVBoxLayout()
        layout.addLayout(form)
        layout.addWidget(btn_ok)
        self.setLayout(layout)

    def get_filter(self):
        return {
            "gender": self.gender_combo.currentText(),
            "ip": self.ip_edit.text().strip(),
            "message": self.msg_edit.text().strip(),
            "action": self.action_combo.currentText(),
            "gift_value": self.gift_value_spin.value(),
            "anchor_nickname": self.anchor_edit.text().strip(),
            "user_nickname": self.username_edit.text().strip(),
            "honor_level": self.honor_level_spin.value(),
            "team_level": self.team_level_spin.value(),
            "follower_count": self.follower_count_spin.value(),
            "follow_status": self.follow_status_combo.currentText(),
            "age": self.age_spin.value(),
            "dedup_uid": self.dedup_checkbox.isChecked()
        }


class FilteredResultsWindow(QDialog):
    avatar_downloaded = Signal(QPixmap)
    # 添加一个用于触发下载的信号
    download_requested = Signal(str)

    def __init__(self, parent=None, data=None):
        super().__init__(parent)
        self.setWindowTitle(F_TITLE)
        self.setWindowIcon(QIcon(ICON_PATH))
        self.resize(1370, 700)

        self.avatar_cache = {}
        self.qr_cache = {}
        self.current_selected_row = -1
        self.current_douyin_id = None
        self.current_avatar_url = None

        # 将筛选数据保存为实例变量
        self.data_to_export = data

        # 初始化图片下载线程
        self._setup_download_thread()
        
        self._setup_ui()
        
        if data:
            self.load_data(data)

        self.table.itemSelectionChanged.connect(self.show_user_details)
        self.avatar_downloaded.connect(self.update_avatar_pixmap)

    def _setup_download_thread(self):
        """设置下载线程"""
        self.download_thread = QThread()
        self.download_worker = ImageDownloadWorker()
        self.download_worker.moveToThread(self.download_thread)
        
        # 连接信号
        self.download_requested.connect(self.download_worker.download_image)
        self.download_worker.image_downloaded.connect(self.on_image_downloaded)
        
        # 启动线程
        self.download_thread.start()

    def _setup_ui(self):
        """设置UI布局"""
        main_layout = QHBoxLayout(self)

        # 左侧：用户数据表格
        table_layout = QVBoxLayout()
        table_layout.addWidget(QLabel("用户数据"))
        
        self.table = QTableWidget(0, 19)
        self.table.setHorizontalHeaderLabels([
            "序号", "主播", "用户名", "动作", "发言", "礼物价值", "荣誉等级", "团等级",
            "关注数", "粉丝数", "关注状态", "性别", "年龄", "ip归属地", "uid",
            "抖音号", "sec_uid", "头像", "时间"
        ])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table_layout.addWidget(self.table)

        main_layout.addLayout(table_layout, stretch=3)

        # 右侧：个人详情页
        details_layout = self._create_details_layout()
        main_layout.addLayout(details_layout, stretch=1)

    def _create_details_layout(self):
        """创建详情页布局"""
        details_layout = QVBoxLayout()
        details_layout.setContentsMargins(10, 10, 10, 10)
        details_layout.setSpacing(5)

        details_content_frame = QFrame()
        details_content_frame.setFrameShape(QFrame.Shape.StyledPanel)
        details_content_frame.setFrameShadow(QFrame.Shadow.Sunken)
        details_hbox = QVBoxLayout(details_content_frame)

        # 头像
        self.label_avatar = QLabel("暂无头像")
        self.label_avatar.setFixedSize(140, 140)
        self.label_avatar.setStyleSheet("border: 1px solid black;")
        self.label_avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # 二维码
        self.label_qrcode = QLabel("二维码")
        self.label_qrcode.setFixedSize(280, 280)
        self.label_qrcode.setStyleSheet("border: 1px solid black;")
        self.label_qrcode.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # 信息表单
        info_form_layout = self._create_info_form()

        details_hbox.addWidget(self.label_avatar)
        details_hbox.addLayout(info_form_layout)
        details_hbox.addWidget(self.label_qrcode)

        # 导出按钮
        self.btn_export = QPushButton("导出")
        self.btn_export.clicked.connect(self.export_users)

        details_layout.addWidget(details_content_frame)
        details_layout.addWidget(self.btn_export)
        details_layout.addStretch()
        
        return details_layout

    def _create_info_form(self):
        """创建信息表单"""
        info_form_layout = QFormLayout()
        
        # 创建所有标签
        self.label_user_nickname = QLabel("无")
        self.label_douyin_id = QLabel("无")
        self.label_fans = QLabel("无")
        self.label_followers = QLabel("无")
        self.label_gender = QLabel("无")
        self.label_age = QLabel("无")
        self.label_city = QLabel("无")
        self.label_honor_level = QLabel("无")
        self.label_team_level = QLabel("无")
        self.label_follow_status = QLabel("无")
        self.label_anchor_nickname = QLabel("无")

        info_form_layout.addRow("用户名:", self.label_user_nickname)
        info_form_layout.addRow("抖音号:", self.label_douyin_id)
        info_form_layout.addRow("粉丝数:", self.label_fans)
        info_form_layout.addRow("关注数:", self.label_followers)
        info_form_layout.addRow("性别:", self.label_gender)
        info_form_layout.addRow("年龄:", self.label_age)
        info_form_layout.addRow("城市:", self.label_city)
        info_form_layout.addRow("荣誉等级:", self.label_honor_level)
        info_form_layout.addRow("团队等级:", self.label_team_level)
        info_form_layout.addRow("观看主播:", self.label_anchor_nickname)
        info_form_layout.addRow("关注状态:", self.label_follow_status)
        
        return info_form_layout

    def load_data(self, data):
        """加载并显示所有筛选后的用户数据。"""
        if not data:
            return
            
        self.table.setRowCount(len(data))
        
        for idx, user_tuple in enumerate(data):
            try:
                # 确保数据完整性
                if len(user_tuple) < 19:
                    print(f"警告：第{idx+1}行数据不完整，跳过")
                    continue
                    
                user = {
                    "anchor_nickname": user_tuple[1],
                    "user_nickname": user_tuple[2],
                    "action": user_tuple[3],
                    "message": user_tuple[4],
                    "gift_value": user_tuple[5],
                    "honor_level": user_tuple[6],
                    "team_level": user_tuple[7],
                    "following_count": user_tuple[8],
                    "follower_count": user_tuple[9],
                    "follow_status": user_tuple[10],
                    "gender": user_tuple[11],
                    "age": user_tuple[12],
                    "ip_location": user_tuple[13],
                    "uid": user_tuple[14],
                    "douyin_id": user_tuple[15],
                    "sec_uid": user_tuple[16],
                    "avatar_url": user_tuple[17],
                    "timestamp": user_tuple[18]
                }
                
                items = [
                    str(idx + 1),
                    user.get("anchor_nickname", ""),
                    user.get("user_nickname", ""),
                    user.get("action", ""),
                    user.get("message", ""),
                    str(user.get("gift_value", "")),
                    str(user.get("honor_level", "")),
                    str(user.get("team_level", "")),
                    str(user.get("following_count", "")),
                    str(user.get("follower_count", "")),
                    user.get("follow_status", ""),
                    user.get("gender", ""),
                    str(user.get("age", "")),
                    user.get("ip_location", ""),
                    user.get("uid", ""),
                    user.get("douyin_id", ""),
                    user.get("sec_uid", ""),
                    user.get("avatar_url", ""),
                    user.get("timestamp", "")
                ]
                
                for col, val in enumerate(items):
                    item = QTableWidgetItem(str(val) if val is not None else "")
                    self.table.setItem(idx, col, item)
                    
            except Exception as e:
                print(f"加载第{idx+1}行数据时出错: {e}")
                continue
        
        self.table.resizeColumnsToContents()

    def show_user_details(self):
        """显示用户详情"""
        selected_items = self.table.selectedItems()
        if not selected_items:
            self._clear_details()
            return

        row = selected_items[0].row()
        self._update_user_info(row)

    def _clear_details(self):
        """清空详情显示"""
        labels = [
            self.label_user_nickname, self.label_douyin_id, self.label_fans,
            self.label_followers, self.label_gender, self.label_age,
            self.label_city, self.label_honor_level, self.label_team_level,
            self.label_follow_status, self.label_anchor_nickname
        ]
        
        for label in labels:
            label.setText("无")
            
        self.label_avatar.setText("暂无头像")
        self.label_avatar.setPixmap(QPixmap())
        self.label_qrcode.setText("二维码")
        self.label_qrcode.setPixmap(QPixmap())
        
        self.current_selected_row = -1
        self.current_douyin_id = None
        self.current_avatar_url = None

    def _update_user_info(self, row):
        """更新用户信息显示"""
        def get_item_text(table, row, col):
            item = table.item(row, col)
            if not item:
                return "无"
            text = item.text().strip()
            return "无" if text in ("", "None", "null") else text

        # 获取用户信息
        user_info = {
            'user_nickname': get_item_text(self.table, row, 2),
            'douyin_id': get_item_text(self.table, row, 15),
            'sec_id': get_item_text(self.table, row, 16),
            'gender': get_item_text(self.table, row, 11),
            'fans': get_item_text(self.table, row, 9),
            'followers': get_item_text(self.table, row, 8),
            'avatar_url': get_item_text(self.table, row, 17),
            'honor_level': get_item_text(self.table, row, 6),
            'team_level': get_item_text(self.table, row, 7),
            'follow_status': get_item_text(self.table, row, 10),
            'city': get_item_text(self.table, row, 13),
            'age': get_item_text(self.table, row, 12),
            'anchor_nickname': get_item_text(self.table, row, 1)
        }

        # 更新标签
        self.label_user_nickname.setText(user_info['user_nickname'])
        self.label_douyin_id.setText(user_info['douyin_id'])
        self.label_gender.setText(user_info['gender'])
        self.label_fans.setText(user_info['fans'])
        self.label_followers.setText(user_info['followers'])
        self.label_honor_level.setText(user_info['honor_level'])
        self.label_team_level.setText(user_info['team_level'])
        self.label_follow_status.setText(user_info['follow_status'])
        self.label_city.setText(user_info['city'])
        self.label_age.setText(user_info['age'])
        self.label_anchor_nickname.setText(user_info['anchor_nickname'])

        # 更新头像
        if user_info['avatar_url'] != self.current_avatar_url:
            self.handle_avatar_update(user_info['avatar_url'])
            self.current_avatar_url = user_info['avatar_url']

        # 更新二维码
        if user_info['sec_id'] != self.current_douyin_id:
            self.handle_qrcode_update(user_info['sec_id'])
            self.current_douyin_id = user_info['sec_id']

        self.current_selected_row = row

    def handle_avatar_update(self, avatar_url):
        """处理头像更新"""
        if not avatar_url or avatar_url == '无':
            self.label_avatar.setText("暂无头像")
            self.label_avatar.setPixmap(QPixmap())
            return

        # 检查缓存
        if avatar_url in self.avatar_cache:
            self.label_avatar.setPixmap(self.avatar_cache[avatar_url])
            return

        # 显示加载状态
        self.label_avatar.setText("加载中...")
        
        # 触发下载（通过信号）
        self.download_requested.emit(avatar_url)

    @Slot(str, QPixmap)
    def on_image_downloaded(self, url, pixmap):
        """处理图片下载完成"""
        if url == self.current_avatar_url:  # 只有当前选中的才更新
            if pixmap.isNull():
                self.label_avatar.setText("头像加载失败")
                self.label_avatar.setPixmap(QPixmap())
            else:
                # 缩放图片
                scaled_pixmap = pixmap.scaled(140, 140,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation)
                self.avatar_cache[url] = scaled_pixmap
                self.label_avatar.setText("")
                self.label_avatar.setPixmap(scaled_pixmap)

    def handle_qrcode_update(self, douyin_id):
        """处理二维码更新"""
        if not douyin_id or douyin_id == '无':
            self.label_qrcode.setText("无抖音号")
            self.label_qrcode.setPixmap(QPixmap())
            return

        # 检查缓存
        if douyin_id in self.qr_cache:
            self.label_qrcode.setPixmap(self.qr_cache[douyin_id])
            return

        try:
            qr_img = generate_qrcode(douyin_id, 20)
            if qr_img is not None:
                byte_arr = io.BytesIO()
                qr_img.save(byte_arr, format='PNG')
                byte_data = byte_arr.getvalue()
                byte_arr.close()
                
                qimage = QImage()
                if qimage.loadFromData(byte_data, 'PNG'):
                    pixmap = QPixmap.fromImage(qimage)
                    scaled_pixmap = pixmap.scaled(280, 280,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation)
                    self.qr_cache[douyin_id] = scaled_pixmap
                    self.label_qrcode.setText("")
                    self.label_qrcode.setPixmap(scaled_pixmap)
                else:
                    self.label_qrcode.setText("二维码加载失败")
            else:
                self.label_qrcode.setText("二维码生成失败")
        except Exception as e:
            self.label_qrcode.setText("二维码错误")
            print(f"二维码更新失败: {e}")

    @Slot(QPixmap)
    def update_avatar_pixmap(self, pixmap):
        """更新头像显示（保持兼容性）"""
        if pixmap is not None and not pixmap.isNull():
            self.label_avatar.setText("")
            self.label_avatar.setPixmap(pixmap)
        else:
            self.label_avatar.setText("头像加载失败")
            self.label_avatar.setPixmap(QPixmap())

    def export_users(self):
        """将筛选结果导出到JSON文件"""
        if not self.data_to_export:
            QMessageBox.warning(self, "错误", "无数据可导出")
            return

        filename, _ = QFileDialog.getSaveFileName(
            self, "导出JSON", "筛选结果.json", "JSON Files (*.json)"
        )
        if not filename:
            return

        try:
            # 确保文件名是完整路径
            if not os.path.isabs(filename):
                filename = os.path.join(RUN_PATH, filename)

            # 转换数据格式
            export_data = []
            for user_tuple in self.data_to_export:
                if len(user_tuple) < 19:
                    continue
                    
                user_dict = {
                    "序号": user_tuple[0],
                    "主播": user_tuple[1],
                    "用户名": user_tuple[2],
                    "动作": user_tuple[3],
                    "发言": user_tuple[4],
                    "礼物价值": user_tuple[5],
                    "荣誉等级": user_tuple[6],
                    "团等级": user_tuple[7],
                    "关注数": user_tuple[8],
                    "粉丝数": user_tuple[9],
                    "关注状态": user_tuple[10],
                    "性别": user_tuple[11],
                    "年龄": user_tuple[12],
                    "ip归属地": user_tuple[13],
                    "uid": user_tuple[14],
                    "抖音号": user_tuple[15],
                    "sec_uid": user_tuple[16],
                    "头像": user_tuple[17],
                    "时间": user_tuple[18]
                }
                export_data.append(user_dict)

            # 写入文件
            with open(filename, "w", encoding="utf-8") as f:
                json.dump(export_data, f, ensure_ascii=False, indent=2)
            
            QMessageBox.information(self, "导出成功", f"已导出 {len(export_data)} 条记录到:\n{filename}")
            
        except Exception as e:
            QMessageBox.critical(self, "导出失败", f"导出时发生错误:\n{str(e)}")

    def closeEvent(self, event):
        """窗口关闭时清理资源"""
        if hasattr(self, 'download_thread') and self.download_thread.isRunning():
            self.download_thread.quit()
            self.download_thread.wait()
        super().closeEvent(event)


# ImageDownloadWorker类保持不变，但需要修改信号发射
class ImageDownloadWorker(QObject):
    image_downloaded = Signal(str, QPixmap)  # url, pixmap
    
    def __init__(self):
        super().__init__()
    
    @Slot(str)
    def download_image(self, url):
        try:
            response = httpx.get(url, timeout=10)
            if response.status_code == 200:
                pixmap = QPixmap()
                if pixmap.loadFromData(response.content):
                    self.image_downloaded.emit(url, pixmap)
                else:
                    self.image_downloaded.emit(url, QPixmap())
            else:
                self.image_downloaded.emit(url, QPixmap())
        except Exception as e:
            print(f"下载图片失败: {e}")
            self.image_downloaded.emit(url, QPixmap())


# 检测系统黑暗模式
def detect_system_dark_mode():
    """检测系统级别的黑暗模式设置"""
    system = platform.system()
    
    if system == "Windows":
        try:
            import winreg
            registry = winreg.ConnectRegistry(None, winreg.HKEY_CURRENT_USER)
            key = winreg.OpenKey(registry, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Themes\Personalize")
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            winreg.CloseKey(key)
            return value == 0  # 0表示黑暗模式
        except:
            pass
    
    elif system == "Darwin":  # macOS
        try:
            import subprocess
            result = subprocess.run(['defaults', 'read', '-g', 'AppleInterfaceStyle'], 
                                  capture_output=True, text=True)
            return 'Dark' in result.stdout
        except:
            pass
    
    elif system == "Linux":
        try:
            # 检查GTK主题设置
            settings = QSettings("org.gnome.desktop.interface", "gtk-theme")
            theme = settings.value("gtk-theme", "")
            return "dark" in theme.lower()
        except:
            pass
    
    # 回退到Qt检测
    app = QApplication.instance()
    if app:
        palette = app.palette()
        return palette.color(QPalette.ColorRole.Window).lightness() < 128
    
    return False

class AdvancedThemeManager:
    def __init__(self, app, main_window):
        self.app = app
        self.main_window = main_window
        self.current_theme = None
        
        # 初始化主题
        self.update_theme()
        
        # 监听系统主题变化
        self.timer = QTimer()
        self.timer.timeout.connect(self.check_theme_change)
        self.timer.start(2000)  # 2秒间隔，减少系统负担
    
    def update_theme(self):
        is_dark = detect_system_dark_mode()
        new_theme = DARK_CYAN_THEME if is_dark else LIGHT_BLUE_THEME
        
        if new_theme != self.current_theme:
            apply_stylesheet(self.app, theme=new_theme)
            self.current_theme = new_theme
            print(f"主题已切换为: {'深色' if is_dark else '浅色'}")
    
    def check_theme_change(self):
        self.update_theme()



class MainWindow(QWidget):
    avatar_downloaded = Signal(QPixmap)
    def __init__(self):
        super().__init__()
        self.setWindowTitle(M_TITLE)
        self.setWindowIcon(QIcon(ICON_PATH))
        self.resize(1200, 700)
        self.live_rooms = {}
        self.active_grabbers = {}

        self.db_manager = DatabaseManager(RUN_PATH)
        self.data_sender = DataSender()
        self.data_grabbers = {}
        
        # --- 添加 QTimer 和数据队列 ---
        self.update_timer = QTimer(self)
        self.update_timer.timeout.connect(self.process_data_from_queue)
        self.update_timer.setInterval(100)  # 调整定时器间隔，例如100毫秒
        self.user_data_queue = collections.deque()

        self.init_ui()
        
        # 获取数据库中的用户总数
        user_count = self.db_manager.get_user_count()
        # 更新统计标签
        self.stats_label.setText(f"总数据数量: {user_count}")

        self.data_sender.data_received.connect(self.handle_received_user_data)
        self.data_sender.status_received.connect(self.handle_received_room_status)
        self.avatar_downloaded.connect(self.update_avatar_pixmap)

        self.current_selected_row = -1
        self.current_douyin_id = None
        self.current_avatar_url = None
        self.avatar_cache = {}
        self.qr_cache = {}

    def init_ui(self):
        # 整体布局：顶层 QVBoxLayout，包含顶部 QHBoxLayout 和底部 QVBoxLayout
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(10)
        
        # --- 顶部区域：直播间数据和个人详情页 ---
        top_layout = QHBoxLayout()
        top_layout.setSpacing(10)
        
        # 左上：直播间数据和按钮
        live_btn_area_layout = QHBoxLayout()
        
        live_table_layout = QVBoxLayout()
        live_table_layout.addWidget(QLabel("直播间数据"))
        self.room_table = QTableWidget(0, 7)
        self.room_table.setHorizontalHeaderLabels([
            "序号", "开播状态", "主播昵称", "直播标题", "在线用户", "点赞数量", "直播地址"
        ])
        self.room_table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        live_table_layout.addWidget(self.room_table)
        
        btn_layout = QVBoxLayout()
        btn_style = "min-width:110px; max-width:130px; min-height:28px; max-height:32px; font-size:14px;"
        v_spacing = 7
        self.btn_add_room = QPushButton("添加直播间")
        self.btn_add_room.setStyleSheet(btn_style)
        self.btn_start = QPushButton("全部开始")
        self.btn_start.setStyleSheet(btn_style)
        self.btn_stop = QPushButton("全部停止")
        self.btn_stop.setStyleSheet(btn_style)
        self.btn_clear_rooms = QPushButton("清空直播间数据")
        self.btn_clear_rooms.setStyleSheet(btn_style)
        self.btn_clear_users = QPushButton("清空用户数据")
        self.btn_clear_users.setStyleSheet(btn_style)
        self.btn_clear_all_data = QPushButton("清空所有数据")
        self.btn_clear_all_data.setStyleSheet(btn_style)
        btn_layout.addStretch()
        btn_layout.addWidget(self.btn_add_room, alignment=Qt.AlignRight)
        btn_layout.addSpacing(v_spacing)
        btn_layout.addWidget(self.btn_start, alignment=Qt.AlignRight)
        btn_layout.addSpacing(v_spacing)
        btn_layout.addWidget(self.btn_stop, alignment=Qt.AlignRight)
        btn_layout.addSpacing(v_spacing)
        btn_layout.addWidget(self.btn_clear_rooms, alignment=Qt.AlignRight)
        btn_layout.addSpacing(v_spacing)
        btn_layout.addWidget(self.btn_clear_users, alignment=Qt.AlignRight)
        btn_layout.addSpacing(v_spacing)
        btn_layout.addWidget(self.btn_clear_all_data, alignment=Qt.AlignRight)
        btn_layout.addStretch()
        btns_container = QWidget()
        btns_container.setLayout(btn_layout)
        btns_container.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Expanding)

        live_btn_area_layout.addLayout(live_table_layout, stretch=10)
        live_btn_area_layout.addWidget(btns_container, stretch=1, alignment=Qt.AlignRight)
        
        top_layout.addLayout(live_btn_area_layout, stretch=3)
        
        # 右上：个人详情页
        user_details_vbox = QVBoxLayout()
        user_details_vbox.setContentsMargins(10, 10, 10, 10)
        user_details_vbox.setSpacing(5)

        details_content_frame = QFrame()
        details_content_frame.setFrameShape(QFrame.StyledPanel)
        details_content_frame.setFrameShadow(QFrame.Sunken)
        
        details_hbox = QHBoxLayout(details_content_frame)

        pic_vbox = QVBoxLayout()
        self.label_avatar = QLabel("暂无头像")
        self.label_avatar.setFixedSize(110, 110)
        self.label_avatar.setStyleSheet("border: 1px solid black;")
        
        self.label_qrcode = QLabel("二维码")
        self.label_qrcode.setFixedSize(120, 120)
        self.label_qrcode.setStyleSheet("border: 1px solid black;")

        pic_vbox.addWidget(self.label_avatar)
        pic_vbox.addWidget(self.label_qrcode)
        
        info_form_layout = QFormLayout()
        self.label_user_nickname_label = QLabel("用户名:")
        self.label_douyin_id_label = QLabel("抖音号:")
        self.label_fans_label = QLabel("粉丝数:")
        self.label_followers_label = QLabel("关注数:")
        self.label_gender_label = QLabel("性别:")
        self.label_age_label = QLabel("年龄:")
        self.label_city_label = QLabel("城市:")
        self.label_honor_level_label = QLabel("荣誉等级:")
        self.label_team_level_label = QLabel("团队等级:")
        self.label_follow_status_label = QLabel("关注状态:")
        self.label_anchor_nickname_label = QLabel("观看主播:")

        self.label_user_nickname = QLabel("无")
        self.label_douyin_id = QLabel("无")
        self.label_fans = QLabel("无")
        self.label_followers = QLabel("无")
        self.label_gender = QLabel("无")
        self.label_age = QLabel("无")
        self.label_city = QLabel("无")
        self.label_honor_level = QLabel("无")
        self.label_team_level = QLabel("无")
        self.label_follow_status = QLabel("无")
        self.label_anchor_nickname = QLabel("无")

        info_form_layout.addRow(self.label_user_nickname_label, self.label_user_nickname)
        info_form_layout.addRow(self.label_douyin_id_label, self.label_douyin_id)
        info_form_layout.addRow(self.label_fans_label, self.label_fans)
        info_form_layout.addRow(self.label_followers_label, self.label_followers)
        info_form_layout.addRow(self.label_gender_label, self.label_gender)
        info_form_layout.addRow(self.label_age_label, self.label_age)
        info_form_layout.addRow(self.label_city_label, self.label_city)
        info_form_layout.addRow(self.label_honor_level_label, self.label_honor_level)
        info_form_layout.addRow(self.label_team_level_label, self.label_team_level)
        info_form_layout.addRow(self.label_anchor_nickname_label, self.label_anchor_nickname)
        info_form_layout.addRow(self.label_follow_status_label, self.label_follow_status)

        details_hbox.addLayout(pic_vbox)
        details_hbox.addLayout(info_form_layout)
        
        user_details_vbox.addWidget(details_content_frame)
        user_details_vbox.addStretch() # 确保内容靠顶部对齐

        top_layout.addLayout(user_details_vbox, stretch=1)
        
        # 将顶部布局添加到主布局
        main_layout.addLayout(top_layout, stretch=1)

        # --- 底部区域：用户数据表格 ---
        user_table_layout = QVBoxLayout()
        user_table_layout.addWidget(QLabel("用户数据"))
        self.user_table = QTableWidget(0, 18)
        self.user_table.setHorizontalHeaderLabels([
            "序号", "主播", "用户名", "动作", "发言", "礼物价值", "荣誉等级", "团等级", "关注数", "粉丝数", "关注状态", 
            "性别", "年龄", "ip归属地", "uid", "抖音号", "sec_uid", "头像"
        ])
        self.user_table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        user_table_layout.addWidget(self.user_table)

        self.btn_filter = QPushButton("筛选")
        self.btn_export = QPushButton("导出")


        stats_layout = QHBoxLayout()
        self.stats_label = QLabel("总数据数量: 0")
        stats_layout.addStretch()
        stats_layout.addWidget(self.btn_filter)
        stats_layout.addWidget(self.btn_export)
        stats_layout.addWidget(self.stats_label)
        user_table_layout.addLayout(stats_layout)
        
        # 将底部布局添加到主布局，并设置拉伸因子
        main_layout.addLayout(user_table_layout, stretch=2)

        # --- 连接信号槽 ---
        self.btn_add_room.clicked.connect(self.add_room)
        self.btn_clear_rooms.clicked.connect(self.clear_rooms)
        self.btn_clear_users.clicked.connect(self.clear_users)
        self.btn_clear_all_data.clicked.connect(self.clear_all_data)
        self.btn_start.clicked.connect(self.start_grab)
        self.btn_stop.clicked.connect(self.stop_grab)
        self.btn_filter.clicked.connect(self.filter_users)
        self.btn_export.clicked.connect(self.export_users)
        self.room_table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.room_table.customContextMenuRequested.connect(self.show_room_context_menu)
        
        self.user_table.itemSelectionChanged.connect(self.show_user_details)
        self.user_table.verticalHeader().setVisible(False)
        self.room_table.verticalHeader().setVisible(False)

    def show_user_details(self):
        selected_items = self.user_table.selectedItems()
        if not selected_items:
            # 清空所有详情页标签
            self.label_user_nickname.setText("无")
            self.label_douyin_id.setText("无")
            self.label_fans.setText("无")
            self.label_followers.setText("无")
            self.label_gender.setText("无")
            self.label_age.setText("无")
            self.label_city.setText("无")
            self.label_honor_level.setText("无")
            self.label_team_level.setText("无")
            self.label_follow_status.setText("无")
            self.label_anchor_nickname.setText("无")
            self.label_avatar.setPixmap(QPixmap())
            self.label_qrcode.setPixmap(QPixmap())
            
            # 重置当前状态
            self.current_selected_row = -1
            self.current_douyin_id = None
            self.current_avatar_url = None
            return

        row = selected_items[0].row()
        
        # 如果选择的是同一行，且不是因为数据更新触发的，则不重新加载
        if row == self.current_selected_row:
            return
            
        def get_item_text(table, row, col):
            item = table.item(row, col)
            return item.text() if item and item.text().strip() != "None" else "无"

        # 从表格中提取所需的数据
        user_nickname = get_item_text(self.user_table, row, 2)
        douyin_id = get_item_text(self.user_table, row, 15)
        sec_id = get_item_text(self.user_table, row, 16)
        gender = get_item_text(self.user_table, row, 11)
        fans = get_item_text(self.user_table, row, 8)
        followers = get_item_text(self.user_table, row, 9)
        avatar_url = get_item_text(self.user_table, row, 17)
        honor_level = get_item_text(self.user_table, row, 6)
        team_level = get_item_text(self.user_table, row, 7)
        follow_status = get_item_text(self.user_table, row, 10)
        city = get_item_text(self.user_table, row, 13)
        age = get_item_text(self.user_table, row, 12)
        anchor_nickname = get_item_text(self.user_table, row, 1)

        # 更新个人详情页的基本信息（这些总是需要更新的）
        self.label_user_nickname.setText(user_nickname)
        self.label_douyin_id.setText(douyin_id)
        self.label_gender.setText(gender)
        self.label_fans.setText(fans)
        self.label_followers.setText(followers)
        self.label_honor_level.setText(honor_level)
        self.label_team_level.setText(team_level)
        self.label_follow_status.setText(follow_status)
        self.label_city.setText(city)
        self.label_age.setText(age)
        self.label_anchor_nickname.setText(anchor_nickname)

        # 处理头像 - 只有当头像URL改变时才重新下载
        if avatar_url != self.current_avatar_url:
            self.handle_avatar_update(avatar_url)
            self.current_avatar_url = avatar_url

        # 处理二维码 - 只有当抖音ID改变时才重新生成
        if sec_id != self.current_douyin_id:
            self.handle_qrcode_update(sec_id)
            self.current_douyin_id = sec_id

        # 更新当前选中行
        self.current_selected_row = row

    def handle_avatar_update(self, avatar_url):
        """处理头像更新"""
        if not avatar_url or avatar_url == '无':
            self.label_avatar.setText("暂无头像")
            self.label_avatar.setPixmap(QPixmap())
            return

        # 检查缓存
        if avatar_url in self.avatar_cache:
            self.label_avatar.setPixmap(self.avatar_cache[avatar_url])
            return

        # 显示加载提示
        self.label_avatar.setText("加载中...")
        
        # 启动新线程下载图片
        thread = threading.Thread(
            target=self.download_image_and_cache, 
            args=(avatar_url, 'avatar'), 
            daemon=True
        )
        thread.start()

    def handle_qrcode_update(self, douyin_id):
        """处理二维码更新"""
        if not douyin_id or douyin_id == '无':
            self.label_qrcode.setText("无抖音号")
            self.label_qrcode.setPixmap(QPixmap())
            return

        # 检查缓存
        if douyin_id in self.qr_cache:
            self.label_qrcode.setPixmap(self.qr_cache[douyin_id])
            return

        # 生成新的二维码
        try:
            qr_img = generate_qrcode(douyin_id)
            if qr_img is not None:
                byte_arr = io.BytesIO()
                qr_img.save(byte_arr, format='PNG')
                byte_data = byte_arr.getvalue()
                byte_arr.close()
                qimage = QImage()
                if qimage.loadFromData(byte_data, 'PNG'):
                    pixmap = QPixmap.fromImage(qimage)
                    scaled_pixmap = pixmap.scaled(120, 120,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation)
                    # 缓存二维码
                    self.qr_cache[douyin_id] = scaled_pixmap
                    self.label_qrcode.setPixmap(scaled_pixmap)
                else:
                    self.label_qrcode.setText("加载失败")
            else:
                self.label_qrcode.setText("生成失败")
        except Exception as e:
            self.label_qrcode.setText("二维码错误")
            print(f"二维码更新失败: {e}")
            traceback.print_exc()

    def download_image_and_cache(self, url, image_type):
        """下载图片并缓存"""
        try:
            if image_type == 'avatar':
                # 下载头像
                response = httpx.get(url, timeout=10)
                if response.status_code == 200:
                    pixmap = QPixmap()
                    pixmap.loadFromData(response.content)
                    
                    if not pixmap.isNull():
                        # 缩放头像
                        scaled_pixmap = pixmap.scaled(120, 120,
                            Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation)
                        
                        # 缓存头像
                        self.avatar_cache[url] = scaled_pixmap
                        
                        # 使用信号更新UI（线程安全）
                        self.avatar_downloaded.emit(scaled_pixmap)
                    else:
                        self.avatar_downloaded.emit(None)
                else:
                    self.avatar_downloaded.emit(None)
                    
        except Exception as e:
            print(f"下载图片失败: {e}")
            self.avatar_downloaded.emit(None)

    def on_avatar_downloaded(self, pixmap):
        """头像下载完成的槽函数"""
        if pixmap is not None:
            self.label_avatar.setPixmap(pixmap)
        else:
            self.label_avatar.setText("头像加载失败")
            self.label_avatar.setPixmap(QPixmap())

    def force_refresh_details(self):
        """强制刷新当前选中行的详情（用于数据更新后）"""
        # 清除缓存状态，强制重新加载
        old_row = self.current_selected_row
        self.current_selected_row = -1
        self.current_douyin_id = None
        self.current_avatar_url = None
        
        # 如果之前有选中行，重新触发显示
        if old_row >= 0:
            self.user_table.selectRow(old_row)
            self.show_user_details()

    def clear_cache(self):
        """清除缓存（可选，用于内存管理）"""
        self.avatar_cache.clear()
        self.qr_cache.clear()

    def update_user_data_and_refresh(self, row_data):
        """更新用户数据后刷新显示的示例函数"""
        # 更新表格数据的逻辑...
        # ...
        
        # 如果更新的是当前选中的行，强制刷新详情
        selected_items = self.user_table.selectedItems()
        if selected_items:
            current_row = selected_items[0].row()
            # 如果需要强制更新特定数据（比如粉丝数变化），可以清除对应缓存
            # 但通常基本信息变化不需要重新下载头像和二维码
            
            # 只更新文本信息，不重新加载图片
            self.update_text_info_only(current_row)

    # 右键菜单槽函数
    def show_room_context_menu(self, pos):
        row = self.room_table.indexAt(pos).row()
        if row >= 0:
            menu = QMenu(self)
            start_action = menu.addAction("开始抓取此直播间")
            stop_action = menu.addAction("停止抓取此直播间")
            del_action = menu.addAction("删除此直播间")

            action = menu.exec(self.room_table.mapToGlobal(pos))
            
            if action == start_action:
                # 获取直播间ID
                live_id_item = self.room_table.item(row, 6) # 直播间地址所在列
                if live_id_item:
                    url = live_id_item.text()
                    try:
                        live_id = get_live_room_id(url)
                        self.start_single_grab(live_id)
                    except ValueError as e:
                        QMessageBox.warning(self, "错误", str(e))

            elif action == stop_action:
                live_id_item = self.room_table.item(row, 6)
                if live_id_item:
                    url = live_id_item.text()
                    try:
                        live_id = get_live_room_id(url)
                        self.stop_single_grab(live_id)
                    except ValueError as e:
                        QMessageBox.warning(self, "错误", str(e))
            elif action == del_action:
                live_id_item = self.room_table.item(row, 6)
                if live_id_item:
                    url = live_id_item.text()
                    try:
                        live_id = get_live_room_id(url)
                        self.delete_room(live_id)
                    except ValueError as e:
                        QMessageBox.warning(self, "错误", str(e))

    # 开始单个直播间抓取方法
    def start_single_grab(self, live_id):
        if live_id in self.data_grabbers and live_id not in self.active_grabbers:
            grabber = self.data_grabbers[live_id]
            grabber.start()
            self.active_grabbers[live_id] = grabber
            QMessageBox.information(self, "提示", f"已开始抓取直播间 {live_id} 的数据")
        else:
            QMessageBox.warning(self, "错误", f"直播间 {live_id} 无法开始抓取，可能正在抓取中或不存在。")

    # 停止单个直播间抓取方法
    def stop_single_grab(self, live_id):
        if live_id in self.active_grabbers:
            grabber = self.active_grabbers.pop(live_id)
            grabber.stop()
            QMessageBox.information(self, "提示", f"已停止抓取直播间 {live_id} 的数据")
        else:
            QMessageBox.warning(self, "错误", f"直播间 {live_id} 未在抓取中。")

    # 删除直播间方法
    def delete_room(self, live_id):
        self.stop_single_grab(live_id)
        if live_id in self.data_grabbers:
            grabber = self.data_grabbers.pop(live_id)
            grabber.stop()
        if live_id in self.live_rooms:
            del self.live_rooms[live_id]
        self.refresh_room_table()

    def add_room(self):
        dialog = AddRoomDialog(self)
        if dialog.exec():
            url = dialog.get_url()
            if not url:
                QMessageBox.warning(self, "错误", "请输入直播间URL")
                return
            try:
                live_id = get_live_room_id(url)
                if live_id in self.live_rooms:
                    QMessageBox.warning(self, "错误", "该直播间已存在")
                    return

                # 在添加时，创建抓取器实例，但暂不启动线程
                grabber = DouyinLiveWebFetcher(
                    live_id,
                    self.data_sender.process_and_send_data,
                    self.data_sender.process_and_send_status
                )
                self.data_grabbers[live_id] = grabber
                
                def fetch_initial_status():
                    try:
                        # 调用后端方法获取初始状态，该方法会触发 status_received 信号
                        grabber.get_room_status()
                    except Exception as e:
                        print(f"获取直播间 {live_id} 初始状态失败: {e}")
                
                threading.Thread(target=fetch_initial_status, daemon=True).start()
                
                self.live_rooms[live_id] = {
                    "live_id": live_id,
                    "url": url,
                    "status": "获取中...",
                    "nickname": "获取中...",
                    "title": "获取中...",
                    "online_users": 0,
                    "likes": 0
                }
                self.refresh_room_table()
            except ValueError as e:
                QMessageBox.warning(self, "错误", str(e))

    def refresh_room_table(self):
        rooms_list = list(self.live_rooms.values())
        self.room_table.setRowCount(len(rooms_list))
        for idx, room in enumerate(rooms_list):
            self.room_table.setItem(idx, 0, QTableWidgetItem(str(idx+1)))
            self.room_table.setItem(idx, 1, QTableWidgetItem(str(room.get("status", ""))))
            self.room_table.setItem(idx, 2, QTableWidgetItem(str(room.get("nickname", ""))))
            self.room_table.setItem(idx, 3, QTableWidgetItem(str(room.get("title", ""))))
            self.room_table.setItem(idx, 4, QTableWidgetItem(str(room.get("online_users", 0))))
            self.room_table.setItem(idx, 5, QTableWidgetItem(str(room.get("likes", 0))))
            self.room_table.setItem(idx, 6, QTableWidgetItem(room.get("url", "")))
        self.room_table.resizeColumnsToContents()

    def clear_rooms(self):
        reply = QMessageBox.question(
            self,
            "确认清空",
            "这会清空直播间数据，您确定要继续吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.stop_grab()
            self.data_grabbers.clear()
            self.live_rooms.clear()
            self.refresh_room_table()
            QMessageBox.information(self, "提示", "已清空直播间数据")
        # else:
        #     QMessageBox.information(self, "提示", "已取消清空直播间操作")

    def start_grab(self):
        if not self.data_grabbers:
            QMessageBox.warning(self, "错误", "请先添加直播间")
            return
        
        for live_id, grabber in self.data_grabbers.items():
            if live_id not in self.active_grabbers:
                grabber.start()
                self.active_grabbers[live_id] = grabber

        QMessageBox.information(self, "提示", "开始抓取用户数据...")

    def stop_grab(self):
        if not self.active_grabbers:
            return
        
        for grabber in self.active_grabbers.values():
            grabber.stop()
        self.active_grabbers.clear()
        QMessageBox.information(self, "提示", "已停止抓取")

    def clear_users(self):
        reply = QMessageBox.question(
            self,
            "确认清空",
            "这会清空用户数据窗口但保留数据，你确定要继续吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.user_table.setRowCount(0)
            self.update_stats_label()
            QMessageBox.information(self, "提示", "已清空所有用户数据")
        # else:
        #     QMessageBox.information(self, "提示", "已取消清空用户数据操作")

    def clear_all_data(self):
        reply = QMessageBox.question(
            self,
            "确认清空",
            "这会清空所有数据，你确定要继续吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.stop_grab()
            self.data_grabbers.clear()
            self.live_rooms.clear()
            self.refresh_room_table()
            self.db_manager.cursor.execute("DELETE FROM users")
            self.db_manager.conn.commit()
            self.user_table.setRowCount(0)
            self.update_stats_label()
            QMessageBox.information(self, "提示", "已清空所有数据")
        # else:
        #     QMessageBox.information(self, "提示", "已取消清空操作")

    @Slot(QPixmap)
    def update_avatar_pixmap(self, pixmap):
        self.label_avatar.setPixmap(pixmap.scaled(self.label_avatar.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    @Slot(str, dict)
    def handle_received_room_status(self, live_id, status_info):
        """ 接收直播间状态数据，并更新直播间表格。 """
        if live_id in self.live_rooms:
            self.live_rooms[live_id].update(status_info)
            self.refresh_room_table()

    @Slot(str, object)
    def handle_received_user_data(self, anchor_nickname, new_users):
        """ 接收用户数据，将其插入数据库并使用队列和定时器进行增量更新。 """
        for user in new_users:
            user["anchor_nickname"] = anchor_nickname
        
        # 将新数据添加到队列
        self.user_data_queue.extend(new_users)
        
        # 立即更新数据库（这是后台操作，不会阻塞GUI）
        self.db_manager.insert_users(new_users)
        
        # 如果定时器未激活，则启动它
        if not self.update_timer.isActive():
            self.update_timer.start()

        self.update_stats_label()

    @Slot()
    def process_data_from_queue(self):
        """ 定时器触发的槽函数，从队列中取出少量数据更新GUI。 """
        batch_size = 10  # 每次更新的行数，可根据需要调整
        
        if not self.user_data_queue:
            self.update_timer.stop()
            return
            
        new_data = [self.user_data_queue.popleft() for _ in range(min(batch_size, len(self.user_data_queue)))]
        
        self.update_user_table_incrementally(new_data)
        
    def update_user_table_incrementally(self, new_data):
        """ 增量更新用户数据表格，将新数据插入到表格顶部。 """
        max_rows = 500
        
        # 保存滚动位置
        current_scroll = self.user_table.verticalScrollBar().value()
        
        # 先批量插入所有新行
        for user in reversed(new_data):
            if self.user_table.rowCount() >= max_rows:
                self.user_table.removeRow(self.user_table.rowCount() - 1)
            
            row_position = 0  # 总是插入到最上面
            self.user_table.insertRow(row_position)
            
            # 这里不设置序号，只设置其他数据
            items = [
                "", # 序号先留空，后面统一设置
                user.get("anchor_nickname", ""),
                user.get("user_nickname", ""),
                user.get("action", ""),
                user.get("message", ""),
                str(user.get("gift_value", 0)),
                str(user.get("honor_level", 0)),
                str(user.get("team_level", 0)),
                str(user["following_count"]),
                str(user["follower_count"]),
                user["follow_status"],
                user.get("gender", ""),
                str(user.get("age", 0)),
                user.get("ip_location", ""),
                str(user.get("uid", "")),
                user.get("douyin_id", ""),
                user.get("sec_uid", ""),
                user.get("avatar_url", ""),
            ]
            for col, val in enumerate(items):
                self.user_table.setItem(row_position, col, QTableWidgetItem(val))
        
        # 批量插入完成后，统一重新设置所有行的序号
        for i in range(self.user_table.rowCount()):
            self.user_table.setItem(i, 0, QTableWidgetItem(str(i + 1)))

        # 恢复滚动位置
        self.user_table.verticalScrollBar().setValue(current_scroll)
        
        self.user_table.resizeColumnsToContents()

    def update_stats_label(self):
        """
        修复：直接通过数据库游标执行SQL来获取用户总数，避免调用不存在的方法。
        """
        self.db_manager.cursor.execute("SELECT COUNT(*) FROM users")
        count = self.db_manager.cursor.fetchone()[0]
        self.stats_label.setText(f"总数据数量: {count}")

    def filter_users(self):
        dialog = UserFilterDialog(self)
        if dialog.exec():
            f = dialog.get_filter()
            sql_query = "SELECT * FROM users WHERE 1=1"
            params = []
            
            # 原有的筛选条件
            if f["gender"] != "全部":
                sql_query += " AND gender = ?"
                params.append(f["gender"])
            if f["ip"]:
                sql_query += " AND ip_location LIKE ?"
                params.append(f"%{f['ip']}%")
            if f["message"]:
                sql_query += " AND message LIKE ?"
                params.append(f"%{f['message']}%")
            if f["action"] != "全部":
                sql_query += " AND action = ?"
                params.append(f["action"])
            if f["gift_value"] > 0:
                sql_query += " AND gift_value >= ?"
                params.append(f["gift_value"])
            
            # 新增的筛选条件
            if f["anchor_nickname"]:
                sql_query += " AND anchor_nickname LIKE ?"
                params.append(f"%{f['anchor_nickname']}%")
            if f["user_nickname"]:
                sql_query += " AND user_nickname LIKE ?"
                params.append(f"%{f['user_nickname']}%")
            if f["honor_level"] > 0:
                sql_query += " AND honor_level >= ?"
                params.append(f["honor_level"])
            if f["team_level"] > 0:
                sql_query += " AND team_level >= ?"
                params.append(f["team_level"])
            if f["follower_count"] > 0:
                sql_query += " AND follower_count >= ?"
                params.append(f["follower_count"])
            if f["follow_status"] != "全部":
                sql_query += " AND follow_status = ?"
                params.append(f["follow_status"])
            if f["age"] > 0:
                sql_query += " AND age >= ?"
                params.append(f["age"])
                
            if f.get("dedup_uid"):
                sql_query += " GROUP BY uid"

            sql_query += " ORDER BY timestamp DESC" 

            self.db_manager.cursor.execute(sql_query, params)
            filtered_data = self.db_manager.cursor.fetchall()
            
            if filtered_data:
                results_window = FilteredResultsWindow(self, data=filtered_data)
                results_window.exec()
            else:
                QMessageBox.information(self, "提示", "没有找到符合条件的数据。")


    # 导出用户数据到JSON文件
    def export_users(self):
        # 更改SQL查询，选择所有字段
        sql_query = "SELECT * FROM users"
        filename, _ = QFileDialog.getSaveFileName(self, "导出JSON", "用户数据.json", "JSON Files (*.json)")
        if not filename:
            return
        filename = os.path.join(RUN_PATH, filename)
        self.db_manager.cursor.execute(sql_query)
        data_to_export = self.db_manager.cursor.fetchall()
        if not data_to_export:
            QMessageBox.warning(self, "错误", "无数据可导出")
            return
        columns = [desc[0] for desc in self.db_manager.cursor.description]
        # 将元组列表转换为包含所有字段的字典列表
        export_data = []
        for user_tuple in data_to_export:
            user_dict = {}
            # 遍历所有字段并创建字典
            for col_name, value in zip(columns, user_tuple):
                user_dict[col_name] = value
            export_data.append(user_dict)
        with open(filename, "w", encoding="utf-8") as f:
            # 使用 json.dump 写入文件，并设置缩进使其可读
            json.dump(export_data, f, ensure_ascii=False, indent=2)
        QMessageBox.information(self, "导出成功", f"已导出到 {filename}")
        
    def closeEvent(self, event):
        self.stop_grab()
        self.db_manager.close()
        event.accept()
 

if __name__ == "__main__":
    app = QApplication(sys.argv)
    
    mw = MainWindow()
    theme_manager = AdvancedThemeManager(app, mw)
    
    mw.show()
    sys.exit(app.exec())