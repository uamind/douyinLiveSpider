#!/usr/bin/python
# coding:utf-8

import codecs
import gzip
import hashlib
import random
import re
import string
import subprocess
import threading
import time
import urllib.parse
from contextlib import contextmanager
from unittest.mock import patch
import os
import requests
import websocket
from py_mini_racer import MiniRacer
from rich.pretty import pprint
from protobuf.douyin import *
from config import *

# 假设 `DataSender` 类和 `liveMan.py` 在同一目录下，或者在 Python 的搜索路径中
# from client_to_gui import DataSender # 移除，因为我们不再通过一个独立的模块来传递数据
# 我们将直接将回调函数作为参数传递给 DouyinLiveWebFetcher 实例

# --- (保持原有的辅助函数和类，如 patched_popen_encoding, generateSignature, generateMsToken) ---
# ... (其余代码保持不变，直接复制即可)
@contextmanager
def patched_popen_encoding(encoding='utf-8'):
    original_popen_init = subprocess.Popen.__init__
    
    def new_popen_init(self, *args, **kwargs):
        kwargs['encoding'] = encoding
        original_popen_init(self, *args, **kwargs)
    
    with patch.object(subprocess.Popen, '__init__', new_popen_init):
        yield


def generateSignature(wss, script_file='sign.js'):
    """
    出现gbk编码问题则修改 python模块subprocess.py的源码中Popen类的__init__函数参数encoding值为 "utf-8"
    """
    params = ("live_id,aid,version_code,webcast_sdk_version,"
              "room_id,sub_room_id,sub_channel_id,did_rule,"
              "user_unique_id,device_platform,device_type,ac,"
              "identity").split(',')
    wss_params = urllib.parse.urlparse(wss).query.split('&')
    wss_maps = {i.split('=')[0]: i.split("=")[-1] for i in wss_params}
    tpl_params = [f"{i}={wss_maps.get(i, '')}" for i in params]
    param = ','.join(tpl_params)
    md5 = hashlib.md5()
    md5.update(param.encode())
    md5_param = md5.hexdigest()
    script_path = os.path.join(LIBRARY_PATH, script_file)
    with codecs.open(script_path, 'r', encoding='utf8') as f:
        script = f.read()
    
    ctx = MiniRacer()
    ctx.eval(script)
    
    try:
        signature = ctx.call("get_sign", md5_param)
        return signature
    except Exception as e:
        print(e)
    

def generateMsToken(length=107):
    """
    产生请求头部cookie中的msToken字段，其实为随机的107位字符
    :param length:字符位数
    :return:msToken
    """
    random_str = ''
    base_str = string.ascii_letters + string.digits + '=_'
    _len = len(base_str) - 1
    for _ in range(length):
        random_str += base_str[random.randint(0, _len)]
    return random_str

# --- 重构后的 DouyinLiveWebFetcher 类 ---
class DouyinLiveWebFetcher:
    def __init__(self, live_id, data_callback, status_callback):
        """
        直播间弹幕抓取对象
        :param live_id: 直播间的直播id
        :param data_callback: 一个可调用的函数，用于接收处理后的数据。这个函数就是
                              MainWindow 中 DataSender 实例的槽函数。
        """
        self.__ttwid = None
        self.__room_id = None
        self.live_id = live_id
        self.live_url = "https://live.douyin.com/"
        self.user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) " \
                          "Chrome/120.0.0.0 Safari/537.36"
        # 移除对 DataSender 的直接引用，转而使用一个回调函数
        self.data_callback = data_callback
        self.status_callback = status_callback
        self.ws = None
        self.nickname = None
        self.user_id = None
        self.room_status = None
        self.title = None
        
    
    def start(self):
        # 使用多线程来运行 WebSocket 连接，避免阻塞 GUI 线程
        threading.Thread(target=self._connectWebSocket, daemon=True).start()
    
    def stop(self):
        if self.ws:
            self.ws.close()
    
    @property
    def ttwid(self):
        # ... (保持不变)
        if self.__ttwid:
            return self.__ttwid
        headers = {
            "User-Agent": self.user_agent,
        }
        try:
            response = requests.get(self.live_url, headers=headers)
            response.raise_for_status()
        except Exception as err:
            print("【X】Request the live url error: ", err)
        else:
            self.__ttwid = response.cookies.get('ttwid')
            return self.__ttwid
    
    @property
    def room_id(self):
        # ... (保持不变)
        if self.__room_id:
            return self.__room_id
        url = self.live_url + self.live_id
        headers = {
            "User-Agent": self.user_agent,
            "cookie": f"ttwid={self.ttwid}&msToken={generateMsToken()}; __ac_nonce=0123407cc00a9e438deb4",
        }
        try:
            response = requests.get(url, headers=headers)
            response.raise_for_status()
        except Exception as err:
            print("【X】Request the live room url error: ", err)
        else:
            match = re.search(r'roomId\\":\\"(\d+)\\"', response.text)
            if match is None or len(match.groups()) < 1:
                print("【X】No match found for roomId")
            
            self.__room_id = match.group(1)
            
            return self.__room_id
    
    def get_room_status(self):
        # ... (保持不变)
        url = ('https://live.douyin.com/webcast/room/web/enter/?aid=6383'
               '&app_name=douyin_web&live_id=1&device_platform=web&language=zh-CN&enter_from=web_live'
               '&cookie_enabled=true&screen_width=1536&screen_height=864&browser_language=zh-CN&browser_platform=Win32'
               '&browser_name=Edge&browser_version=133.0.0.0'
               f'&web_rid={self.live_id}'
               f'&room_id_str={self.room_id}'
               '&enter_source=&is_need_double_stream=false&insert_task_id=&live_reason='
               '&msToken=&a_bogus=')
        resp = requests.get(url, headers={
            'User-Agent': self.user_agent,
            'Cookie': f'ttwid={self.ttwid};'
        })
        data = resp.json().get('data')
        if data:
            self.room_status = data.get('room_status')
            user = data.get('user')

            title = data['data'][0].get('title')
            
            pprint(title)
            self.user_id = user.get('id_str')
            self.nickname = user.get('nickname')
            self.title = title
            print(f"【{self.nickname}】[{self.user_id}]直播间：{['正在直播', '已结束'][bool(self.room_status)]}.")

            # --- 新增：向前端发送直播间状态更新 ---
            status_info = {
                "live_id": self.live_id,
                "nickname": self.nickname,
                "status": "正在直播" if not self.room_status else "已结束",
                "title": self.title,
                "online_users": data.get('room_info', {}).get('user_count_str', '0')
            }
            self.status_callback(self.live_id, status_info)

    def _connectWebSocket(self):
        # ... (保持不变)
        wss = ("wss://webcast100-ws-web-lq.douyin.com/webcast/im/push/v2/?app_name=douyin_web"
               "&version_code=180800&webcast_sdk_version=1.0.14-beta.0"
               "&update_version_code=1.0.14-beta.0&compress=gzip&device_platform=web&cookie_enabled=true"
               "&screen_width=1536&screen_height=864&browser_language=zh-CN&browser_platform=Win32"
               "&browser_name=Mozilla"
               "&browser_version=5.0%20(Windows%20NT%2010.0;%20Win64;%20x64)%20AppleWebKit/537.36%20(KHTML,"
               "%20like%20Gecko)%20Chrome/126.0.0.0%20Safari/537.36"
               "&browser_online=true&tz_name=Asia/Shanghai"
               "&cursor=d-1_u-1_fh-7392091211001140287_t-1721106114633_r-1"
               f"&internal_ext=internal_src:dim|wss_push_room_id:{self.room_id}|wss_push_did:7319483754668557238"
               f"|first_req_ms:1721106114541|fetch_time:1721106114633|seq:1|wss_info:0-1721106114633-0-0|"
               f"wrds_v:7392094459690748497"
               f"&host=https://live.douyin.com&aid=6383&live_id=1&did_rule=3&endpoint=live_pc&support_wrds=1"
               f"&user_unique_id=7319483754668557238&im_path=/webcast/im/fetch/&identity=audience"
               f"&need_persist_msg_count=15&insert_task_id=&live_reason=&room_id={self.room_id}&heartbeatDuration=0")
        
        signature = generateSignature(wss)
        wss += f"&signature={signature}"
        
        headers = {
            "cookie": f"ttwid={self.ttwid}",
            'user-agent': self.user_agent,
        }
        self.ws = websocket.WebSocketApp(wss,
                                         header=headers,
                                         on_open=self._wsOnOpen,
                                         on_message=self._wsOnMessage,
                                         on_error=self._wsOnError,
                                         on_close=self._wsOnClose)
        try:
            self.ws.run_forever()
        except Exception:
            self.stop()
            raise
    
    def _sendHeartbeat(self):
        # ... (保持不变)
        while True:
            try:
                heartbeat = PushFrame(payload_type='hb').SerializeToString()
                self.ws.send(heartbeat, websocket.ABNF.OPCODE_PING)
                print("【√】发送心跳包")
            except Exception as e:
                print("【X】心跳包检测错误: ", e)
                break
            else:
                time.sleep(5)
    
    def _wsOnOpen(self, ws):
        print("【√】WebSocket连接成功.")
        # 在这里启动心跳线程，但请注意，PySide6 应用应该在后台线程中运行 WebSocket
        # 否则会阻塞 GUI。我们已在 `start()` 中处理了这一点。
        threading.Thread(target=self._sendHeartbeat, daemon=True).start()
    
    def _wsOnMessage(self, ws, message):
        # ... (保持不变，但下面的 _parse*Msg 方法会调用 data_callback)
        package = PushFrame().parse(message)
        response = Response().parse(gzip.decompress(package.payload))
        
        if response.need_ack:
            ack = PushFrame(log_id=package.log_id,
                            payload_type='ack',
                            payload=response.internal_ext.encode('utf-8')
                            ).SerializeToString()
            ws.send(ack, websocket.ABNF.OPCODE_BINARY)
        
        for msg in response.messages_list:
            method = msg.method
            try:
                {
                    'WebcastChatMessage': self._parseChatMsg,
                    'WebcastGiftMessage': self._parseGiftMsg,
                    'WebcastLikeMessage': self._parseLikeMsg,
                    'WebcastMemberMessage': self._parseMemberMsg,
                    'WebcastSocialMessage': self._parseSocialMsg,
                    'WebcastRoomUserSeqMessage': self._parseRoomUserSeqMsg,
                    'WebcastFansclubMessage': self._parseFansclubMsg,
                    'WebcastControlMessage': self._parseControlMsg,
                    'WebcastEmojiChatMessage': self._parseEmojiChatMsg,
                    'WebcastRoomStatsMessage': self._parseRoomStatsMsg,
                    'WebcastRoomMessage': self._parseRoomMsg,
                    'WebcastRoomRankMessage': self._parseRankMsg,
                    'WebcastRoomStreamAdaptationMessage': self._parseRoomStreamAdaptationMsg,
                }.get(method)(msg.payload)
            except Exception as e:
                print(f"【X】解析消息失败，方法：{method}, 错误：{e}")

    def _wsOnError(self, ws, error):
        print("WebSocket error: ", error)
    
    def _wsOnClose(self, ws, *args):
        self.get_room_status()
        print("WebSocket connection closed.")
    

    def _extract_user_data(self, user: User, action: str, message: str, gift_value: int = 0):
        """
        根据 User 结构体和事件信息，生成一个统一格式的字典。
        """
        # pprint(user)
        following_count = user.follow_info.following_count # 关注数量
        follower_count = user.follow_info.follower_count # 粉丝数量
        follow_status = user.follow_info.follow_status # 关注状态
        pay_level = user.pay_grade.level # 付费等级
        fans_club_level = user.fans_club.data.level if user.fans_club and user.fans_club.data else 0
        sec_uid = user.sec_uid
        birthday = user.birthday
        status = "未关注"
        if follow_status:
            status = "已关注"
        if not sec_uid:
            user.id_str = ''
        
        return {
            "birthday": birthday,
            "uid": str(user.id_str) if user.id_str else str(user.id),
            "user_nickname": user.nick_name,
            "douyin_id": user.display_id,  # display_id 通常是抖音号
            "action": action,
            "message": message,
            "gift_value": gift_value,
            "honor_level": pay_level,
            "team_level": fans_club_level,
            "gender": ["女", "男"][user.gender] if user.gender in [0, 1] else "未知",
            "age": user.age_range if user.age_range is not None else 0,
            "ip_location": user.city,
            "avatar_url": user.avatar_thumb.url_list_list[0] if user.avatar_thumb.url_list_list else '',
            "following_count": following_count,
            "follower_count": follower_count,
            "follow_status": status,
            "sec_uid": sec_uid,
        }

    def _parseChatMsg(self, payload):
        message = ChatMessage().parse(payload)
        user_data = self._extract_user_data(
            user=message.user,
            action="发言",
            message=message.content,
        )
        self.data_callback(self.nickname, [user_data])

    def _parseGiftMsg(self, payload):
        message = GiftMessage().parse(payload)
        # pprint(message)
        # 根据 GiftStruct 中的 diamond_count 计算礼物价值
        gift_value = message.gift.diamond_count * message.combo_count
        user_data = self._extract_user_data(
            user=message.user,
            action="送礼",
            message=f"{message.gift.name} x{message.combo_count}",
            gift_value=gift_value,
        )
        self.data_callback(self.nickname, [user_data])
    
    def _parseLikeMsg(self, payload):
        message = LikeMessage().parse(payload)
        user_data = self._extract_user_data(
            user=message.user,
            action="点赞",
            message=f"点了 {message.count} 个赞",
        )
        self.data_callback(self.nickname, [user_data])
    
    def _parseMemberMsg(self, payload):
        message = MemberMessage().parse(payload)
        user_data = self._extract_user_data(
            user=message.user,
            action="进入",
            message="进入了直播间",
        )
        self.data_callback(self.nickname, [user_data])
    
    def _parseSocialMsg(self, payload):
        message = SocialMessage().parse(payload)
        user_data = self._extract_user_data(
            user=message.user,
            action="关注",
            message="关注了主播",
        )
        self.data_callback(self.nickname, [user_data])
    
    def _parseEmojiChatMsg(self, payload):
        message = EmojiChatMessage().parse(payload)
        user_data = self._extract_user_data(
            user=message.user,
            action="发言",
            message=f"[表情包]: {message.default_content}",
        )
        self.data_callback(self.nickname, [user_data])

    def _parseRoomUserSeqMsg(self, payload):
        message = RoomUserSeqMessage().parse(payload)
        print(f"【统计msg】当前观看人数: {message.total}, 累计观看人数: {message.total_pv_for_anchor}")
        
        # --- 新增：向前端发送观看人数和点赞数更新 ---
        status_info = {
            "live_id": self.live_id,
            "online_users": message.total,
            "likes": message.total_pv_for_anchor,
            "nick_name": self.nickname,
            "room_status": self.room_status,
            "title": self.title
        }
        self.status_callback(self.live_id, status_info)
    
    def _parseControlMsg(self, payload):
        message = ControlMessage().parse(payload)
        if message.status == 3:
            print("直播间已结束")
            self.stop()
    
    def _parseFansclubMsg(self, payload):
        # 粉丝团消息可能不涉及新用户行为，可以根据需要决定是否解析
        message = FansclubMessage().parse(payload)
        print(f"【粉丝团msg】 {message.content}")


    def _parseRoomMsg(self, payload):
        message = RoomMessage().parse(payload)
        # 房间信息通常不对应具体用户，这里不发送用户数据
        print(f"【直播间msg】直播间id:{message.common.room_id}")
    
    def _parseRoomStatsMsg(self, payload):
        message = RoomStatsMessage().parse(payload)
        # 统计信息不对应具体用户，这里不发送用户数据
        print(f"【直播间统计msg】{message.display_long}")
    
    def _parseRankMsg(self, payload):
        message = RoomRankMessage().parse(payload)
        # 排行榜信息不对应具体用户，这里不发送用户数据
        # print(f"【直播间排行榜msg】{message.ranks_list}")
    
    def _parseControlMsg(self, payload):
        '''直播间状态消息'''
        message = ControlMessage().parse(payload)
        if message.status == 3:
            print("直播间已结束")
            self.stop()
    
    def _parseRoomStreamAdaptationMsg(self, payload):
        message = RoomStreamAdaptationMessage().parse(payload)
        print(f'直播间adaptation: {message.adaptation_type}')