"""大湾区 9+2 城市注册表：广州（默认）+ 深圳/珠海/佛山/惠州/东莞/中山/江门/肇庆 + 香港/澳门。

坐标为市中心近似（内地 GCJ-02，港澳 WGS-84 近似）；adcode 供高德/百度天气接口。
港澳 special=True：行程含港澳时输出证件/签注/货币提示（只提示，不代办）。
"""
from __future__ import annotations

from .models import City

# code, 名称, 英文, lat, lng, adcode, 货币, 主要枢纽, 一句话
_RAW = [
    ("guangzhou", "广州", "Guangzhou", 23.1187, 113.3216, "440100", "CNY",
     "广州南站 / 广州东站 / 白云机场", "千年商都，早茶与珠江夜色"),
    ("shenzhen", "深圳", "Shenzhen", 22.5431, 114.0579, "440300", "CNY",
     "深圳北站 / 福田站 / 宝安机场", "创新之城，海湾与主题乐园"),
    ("zhuhai", "珠海", "Zhuhai", 22.2707, 113.5767, "440400", "CNY",
     "珠海站（拱北）/ 金湾机场", "百岛之市，情侣路与长隆"),
    ("foshan", "佛山", "Foshan", 23.0215, 113.1214, "440600", "CNY",
     "佛山西站 / 广佛线", "武术之乡，顺德美食天下"),
    ("huizhou", "惠州", "Huizhou", 23.1115, 114.4152, "441300", "CNY",
     "惠州南站 / 惠州北站", "西湖与巽寮湾，半城山色半城湖"),
    ("dongguan", "东莞", "Dongguan", 23.0207, 113.7518, "441900", "CNY",
     "虎门站 / 东莞站", "虎门销烟地，松山湖科技城"),
    ("zhongshan", "中山", "Zhongshan", 22.5176, 113.3926, "442000", "CNY",
     "中山站 / 中山北站", "伟人故里，岐江夜色"),
    ("jiangmen", "江门", "Jiangmen", 22.5787, 113.0819, "440700", "CNY",
     "江门站 / 江门东站", "开平碉楼，侨乡世界遗产"),
    ("zhaoqing", "肇庆", "Zhaoqing", 23.0472, 112.4651, "441200", "CNY",
     "肇庆东站 / 肇庆站", "七星岩与鼎湖山，岭南山水"),
    ("hongkong", "香港", "Hong Kong", 22.3027, 114.1772, "", "HKD",
     "香港西九龙站 / 香港国际机场", "东方之珠，维港与离岛"),
    ("macau", "澳门", "Macau", 22.1935, 113.5410, "", "MOP",
     "拱北口岸 / 港珠澳大桥澳门口岸", "世界遗产老城，蛋挞与葡韵"),
]

CITIES: list[City] = [
    City(code=r[0], name=r[1], name_en=r[2], lat=r[3], lng=r[4], adcode=r[5],
         currency=r[6], hub=r[7], tagline=r[8], special=r[0] in ("hongkong", "macau"))
    for r in _RAW
]
CITY_MAP: dict[str, City] = {c.code: c for c in CITIES}
_NAME_TO_CODE = {c.name: c.code for c in CITIES}
# 常见别称/简称
_ALIASES = {"港": "hongkong", "澳": "macau", "穗": "guangzhou", "鹏城": "shenzhen",
            "莞": "dongguan", "禅城": "foshan", "顺德": "foshan", "香洲": "zhuhai"}

DEFAULT_CITY = "guangzhou"
# 「大湾区」泛称时的经典联游默认组合（避免 11 城塞进有限天数）
GBA_CLASSIC = ["guangzhou", "shenzhen", "zhuhai", "hongkong", "macau"]

CURRENCY_SYMBOL = {"CNY": "¥", "HKD": "HK$", "MOP": "MOP$"}
# 预算折算人民币的近似汇率（演示级，实际以当日牌价为准）
TO_CNY = {"CNY": 1.0, "HKD": 0.92, "MOP": 0.89}


def resolve_city(value: str) -> str | None:
    """把 code / 中文名 / 别称统一成 code，认不出返回 None。"""
    v = (value or "").strip()
    if v in CITY_MAP:
        return v
    if v in _NAME_TO_CODE:
        return _NAME_TO_CODE[v]
    return _ALIASES.get(v)


def resolve_cities(values: list[str] | None) -> list[str]:
    """批量解析并去重保序；全部认不出时回退默认广州。"""
    out: list[str] = []
    for v in values or []:
        code = resolve_city(v)
        if code and code not in out:
            out.append(code)
    return out or [DEFAULT_CITY]


def special_tips(city_codes: list[str]) -> list[str]:
    """港澳特别提示：证件/签注/货币/交通卡。只提示，不代办。"""
    tips: list[str] = []
    if "hongkong" in city_codes:
        tips += [
            "香港：需港澳通行证 + 有效赴港签注（个人游 G 签/团队游 L 签以签注类型为准），出发前核对签注次数与有效期，本系统只提示不代办。",
            "香港货币为港币（HK$），预算已按约 1 HK$ ≈ ¥0.92 折算；地铁巴士可用八达通或乘车码。",
        ]
    if "macau" in city_codes:
        tips += [
            "澳门：需港澳通行证 + 有效赴澳签注，出发前核对签注次数与有效期，本系统只提示不代办。",
            "澳门货币为澳门币（MOP$），预算已按约 1 MOP$ ≈ ¥0.89 折算；港币在澳门普遍通用，公交可用澳门通/乘车码。",
        ]
    if "hongkong" in city_codes or "macau" in city_codes:
        tips.append("过关预留 30-60 分钟，证件随身携带；内地手机卡提前开通港澳漫游或购买流量包。")
    return tips
