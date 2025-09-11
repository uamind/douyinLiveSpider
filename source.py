import os,sys

def resource_path():
    """获取资源文件的绝对路径"""
    if hasattr(sys, '_MEIPASS'):
        return sys._MEIPASS
    return os.path.abspath('.')

def get_platform():
    """获取当前操作系统"""
    if sys.platform == "win32":
        platform = "win"
    elif sys.platform == "darwin":
        platform = "mac"
    elif sys.platform == "linux":
        platform = "linux"
    else:
        platform = "unknown"
    return platform

def run_path():
    """获取当前运行脚本的绝对路径"""
    return os.path.dirname(sys.argv[0])

# 从文件中获取参数并更新类属性
def getIni(class_instance, filename):
    params = {}
    try:
        with open(filename, 'r') as file:
            for line in file:
                # 拆分行
                parts = line.strip().split(' = ')
                # 检查拆分结果的长度
                if len(parts) == 2:
                    key, value = parts
                elif len(parts) == 1:
                    key = parts[0]
                    value = ""  # 或者设置为其他默认值
                else:
                    continue  # 如果长度不是1或2，则跳过该行
                if hasattr(class_instance, key):
                    setattr(class_instance, key, value)
                params[key] = value

            return params
        
    except Exception as e:
        print("@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@")
        createIni(filename)
        print(e)
        print("@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@")
        return e

def createIni(filename):
    params = {
        "url": "",
        "proxyUrl": "",
        "proxyUrl2": "",
        "lowCount": "1",
        "highCount": "1",
        "linkOne": "0.6",
        "androidCount": "0.7",
        "lowRemain": "2",
        "highRemain": "4",
        "lowTaskTime": "5",
        "highTaskTime": "30",
        "taskCount": "1",
        "androidWechatVer": "8.0.49.2600(0x28003157)",
        "iphoneWechatVer": "8.0.49(0x18003133)",
        "openWrtIP": "192.168.50.2",
        "openWrtID": "v2NtAbm6",
        "openWrtText": "李晃",
    }
    with open(filename, 'w') as file:
        for key, value in params.items():
            file.write(f"{key} = {value}\n")

# 将配置保存到文件
def saveIni(set_dict,filename):
    params = {
        "url",
        "proxyUrl",
        "proxyUrl2",
        "lowCount",
        "highCount",
        "linkOne",
        "androidCount",
        "lowRemain",
        "highRemain",
        "lowTaskTime",
        "highTaskTime",
        "taskCount",
        "androidWechatVer",
        "iphoneWechatVer",
        "openWrtIP",
        "openWrtID",
        "openWrtText",
    }
    with open(filename, 'w', encoding='utf-8') as file:
        for key, value in set_dict.items():
            if key in params:
                file.write(f"{key} = {value}\n")